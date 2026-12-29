"""Synthetic nine-system chapter library with native Word coordinates."""

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

# Same numbers and overlapping names are intentional. Order is a display property.
CHAPTERS = (
    ("车身", "4路展示", "sun", "sky"),
    ("底盘", "轮廓图形", "wave", "dot"),
    ("电器", "4路展示", "wave", "dot"),
    ("热管理", "送风动画", "flash", "still"),
    ("三电", "能量面板", "pulse", "steady"),
    ("上下客", "呼叫灯光", "flash", "still"),
    ("饰件", "侧边饰图", "sun", "sky"),
    ("上退电", "欢迎界面", "pulse", "steady"),
    ("通用", "标牌底纹", "sun", "sky"),
)


def revision(paragraph, kind, text):
    wrapper = OxmlElement(f"w:{kind}")
    wrapper.set(qn("w:id"), "7" if kind == "del" else "8")
    run = OxmlElement("w:r")
    fragment = OxmlElement("w:delText" if kind == "del" else "w:t")
    fragment.text = text
    run.append(fragment)
    wrapper.append(run)
    paragraph._p.append(wrapper)


def chapters(*, version="Q.1", systems=CHAPTERS):
    doc = Document()
    doc.add_paragraph(f"功能库 {version}")
    for system, name, first, second in systems:
        doc.add_heading(system, 1)
        level = 2
        if system in {"底盘", "上退电"}:
            doc.add_heading("08 展示分区", 2)
            level = 3
        doc.add_heading(f"08.2 {name}", level)
        doc.add_paragraph("版本数 2")
        if system == "车身":
            doc.add_paragraph("共用说明 展示模式下使用")
        for local, title, pattern in (("01", "1号图案", first), ("02", "2号图案", second)):
            doc.add_heading(f"08.2.{local} {title}", level + (2 if system == "三电" else 1))
            if system == "车身" and local == "01":
                p = doc.add_paragraph("展示")
                revision(p, "del", "旧图")
                revision(p, "ins", "日光")
                p.add_run("图案")
                table = doc.add_table(rows=1, cols=2)
                table.cell(0, 0).text = "组合动作"
                parent = table.cell(0, 1)
                parent.text = "先点亮"
                parent.add_table(rows=1, cols=1).cell(0, 0).text = "再显示图案"
                parent.add_paragraph("保持显示")
            else:
                doc.add_paragraph(f"{name}显示 {pattern} 图案")
            doc.add_paragraph("适用条件")
            if system == "电器":
                doc.add_paragraph("设置 pattern =")
                doc.add_paragraph(pattern)
            else:
                doc.add_paragraph(f"设置 pattern = {pattern}")
    return doc
