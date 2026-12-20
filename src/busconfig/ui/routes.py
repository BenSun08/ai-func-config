"""Read authenticated projections. Changes always use the same versioned HTTP API."""

from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Request
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from starlette.responses import HTMLResponse, RedirectResponse
from starlette.staticfiles import StaticFiles

from busconfig.api import intake, knowledge, orders, runs, views
from busconfig.api.boundary import FunctionSegment, Problem, PublicId, function_segment
from busconfig.domain.diagnostics import public_issue_code
from busconfig.persistence.artifacts import load_artifacts
from busconfig.persistence.records import Conflict
from busconfig.review.branch_history import rejected_dependencies
from busconfig.ui import presentation as p

_ROOT = Path(__file__).parent
_TEMPLATES = Environment(
    loader=FileSystemLoader(_ROOT / "templates"),
    autoescape=True,
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
_TEMPLATES.filters.update(
    name=p.label,
    public_code=public_issue_code,
    guidance=p.guidance,
    short=p.short,
    show=p.display,
    stamp=p.local_time,
    pretty=p.raw_json,
    segment=function_segment,
    part=lambda value: quote(value, safe=""),
)
router = APIRouter(prefix="/app")


def _page(request, template, title, *, order=None, decision=None, **data):
    user = request.state.user
    instances, labelled = p.allocation_instances(decision) if decision else ({}, set())
    return HTMLResponse(
        _TEMPLATES.get_template(template + ".html").render(
            title=title,
            nav=template,
            user=user,
            order=order,
            d=decision,
            joint_instances=instances,
            joint_facts=labelled,
            editor=bool(user and user.role in {"editor", "reviewer"}),
            reviewer=bool(user and user.role == "reviewer"),
            **data,
        )
    )


def install(app, accounts):
    @app.get("/")
    def home(request: Request):
        try:
            accounts.identity(request)
        except Problem:
            return _page(request, "login", "登录", expired="expired" in request.query_params)
        return RedirectResponse("/app", 303)

    app.mount("/assets", StaticFiles(directory=_ROOT / "assets"), name="assets")
    app.include_router(router)


@router.get("")
def dashboard(request: Request, offset: int = 0):
    repo = request.app.state.runner.repo
    return _page(
        request,
        "orders",
        "订单工作台",
        page=orders.order_rows(repo, offset),
        offset=offset,
        **knowledge.releases_view(repo.db),
    )


@router.get("/knowledge")
def catalog(request: Request):
    db = request.app.state.runner.repo.db
    return _page(
        request, "knowledge", "知识库", **knowledge.imports_view(db), **knowledge.releases_view(db)
    )


@router.get("/knowledge/{identity}")
def inspect(request: Request, identity: PublicId):
    runner = request.app.state.runner
    draft = knowledge.get_import(runner.repo.db, identity)
    # A failed source check blocks publication, but not inspection of its audit record.
    validated = warning = None
    if draft["releasable"]:
        try:
            validated = knowledge.reviewed_bytes(runner, draft)
        except Conflict as exc:
            if str(exc) == "KNOWLEDGE_CONTENT_CONFLICT":
                action = (
                    "请联系资料编辑员或审核员核对版本并重新导入"
                    if request.state.user.role == "viewer"
                    else "请核对版本并重新导入"
                )
                warning = f"原始文件不符合当前校验规则，{action}"
            elif str(exc) == "ARTIFACT_MISMATCH":
                warning = "原始文件校验失败，请联系管理员核对并恢复原件"
            else:
                raise
        except OSError:
            warning = "原始文件暂时无法读取，请联系管理员核对存储"
    with runner.repo.db.connect() as c:
        published = c.execute(
            "SELECT import_id,reviewer,reason FROM knowledge_release WHERE snapshot_id=%s",
            (draft["snapshot_id"],),
        ).fetchone()
    return _page(
        request,
        "knowledge_detail",
        "核对知识版本",
        draft=draft,
        contents=validated,
        warning=warning,
        published=published,
    )


@router.get("/orders/{order_id}")
def open_order(request: Request, order_id: PublicId):
    order = runs.order_view(request.app.state.runner.repo, order_id)
    current = order["current_revision_id"]
    return RedirectResponse(
        "/app/decisions/" + quote(current, safe="")
        if current
        else "/app/orders/" + quote(order_id, safe="") + "/sources",
        303,
    )


@router.get("/orders/{order_id}/sources")
def sources(request: Request, order_id: PublicId):
    runner = request.app.state.runner
    order = runs.order_view(runner.repo, order_id)
    receipt = order["import_id"]
    data = None
    if receipt:
        try:
            data = intake.import_view(runner, order_id, receipt)
        except Conflict as exc:
            if str(exc) != "ARTIFACT_MISMATCH":
                raise
        except OSError:
            pass
    return _page(
        request,
        "sources",
        "订单资料",
        order=order,
        receipt=data,
        **knowledge.releases_view(runner.repo.db),
    )


@router.get("/orders/{order_id}/history")
def history(request: Request, order_id: PublicId):
    order = runs.order_view(request.app.state.runner.repo, order_id)
    return _page(request, "history", "版本与导出", order=order)


@router.get("/runs/{run_id}")
def run(request: Request, run_id: PublicId):
    runner = request.app.state.runner
    run = runner.status(run_id)
    return _page(
        request, "run", "运行记录", order=runs.order_view(runner.repo, run.order_id), job=run
    )


def _data(request, rid):
    repo = request.app.state.runner.repo
    artifacts = load_artifacts(repo, rid)
    decision = views.decision_summary(artifacts, request.app.state.runner.store)
    # The navigation may link to a newer order. All review actions bind the pinned decision.
    order = runs.order_view(repo, decision["order_id"])
    return artifacts, decision, order


@router.get("/decisions/{rid}")
def decision_page(request: Request, rid: PublicId):
    artifacts, decision, order = _data(request, rid)
    return _page(
        request,
        "decision",
        "全单审核",
        order=order,
        decision=decision,
        inventory=p.inventory(decision),
        rejected=rejected_dependencies(artifacts.evidence),
        docs={doc.document_id: doc for doc in decision["documents"]},
        source_links=p.issue_sources(decision["residual_evidence"]),
        links=artifacts.evidence.plan.coverage_claims,
    )


@router.get("/decisions/{rid}/functions/{fid}")
def function_page(request: Request, rid: PublicId, fid: FunctionSegment):
    artifacts, decision, order = _data(request, rid)
    detail = views.function_detail(artifacts, fid)
    return _page(
        request,
        "function",
        p.label(fid),
        order=order,
        decision=decision,
        detail=detail,
        rejected=rejected_dependencies(artifacts.evidence),
        source_links=p.issue_sources(decision["residual_evidence"]),
        **p.comparison(detail),
    )
