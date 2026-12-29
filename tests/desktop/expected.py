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
