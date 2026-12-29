"""Test-only assertions. Do not distribute these with the application or input bundle."""

SYSTEMS = {
    "车身": "F-SKY",
    "底盘": "F-RING",
    "电器": "F-GLOW",
    "热管理": "F-FAN",
    "三电": "F-PACK",
    "上下客": "F-CALL",
    "饰件": "F-TRIM",
    "上退电": "F-WAKE",
    "通用": "F-FONT",
}

COMPLETE = {fid: fid[2:] + "-A.1" for fid in SYSTEMS.values()}
ALTERNATIVE = {fid: fid[2:] + "-B.1" for fid in SYSTEMS.values()}

# Hand annotations in system order. Never derive H's names, bodies or
# conditions from either the Word renderer or the inventory under test.
QUARTZ = (
    (
        "车身",
        "4路展示",
        ("sun", "共用说明 展示模式下使用\n展示日光图案\n组合动作\n先点亮\n再显示图案\n保持显示"),
        ("sky", "共用说明 展示模式下使用\n4路展示显示 sky 图案"),
    ),
    ("底盘", "轮廓图形", ("wave", "轮廓图形显示 wave 图案"), ("dot", "轮廓图形显示 dot 图案")),
    ("电器", "4路展示", ("wave", "4路展示显示 wave 图案"), ("dot", "4路展示显示 dot 图案")),
    (
        "热管理",
        "送风动画",
        ("flash", "送风动画显示 flash 图案"),
        ("still", "送风动画显示 still 图案"),
    ),
    (
        "三电",
        "能量面板",
        ("pulse", "能量面板显示 pulse 图案"),
        ("steady", "能量面板显示 steady 图案"),
    ),
    (
        "上下客",
        "呼叫灯光",
        ("flash", "呼叫灯光显示 flash 图案"),
        ("still", "呼叫灯光显示 still 图案"),
    ),
    ("饰件", "侧边饰图", ("sun", "侧边饰图显示 sun 图案"), ("sky", "侧边饰图显示 sky 图案")),
    (
        "上退电",
        "欢迎界面",
        ("pulse", "欢迎界面显示 pulse 图案"),
        ("steady", "欢迎界面显示 steady 图案"),
    ),
    ("通用", "标牌底纹", ("sun", "标牌底纹显示 sun 图案"), ("sky", "标牌底纹显示 sky 图案")),
)
