"""本地教学语料：模拟的原始文件与任务。

真实子网里这些原件来自政府网站、气象机构、港务记录等公开来源；
教学链用固定语料代替抓取，保证评分可复现、可离线运行。
origin 表示来源关系图谱里的根来源：转载媒体与原始通告共享同一个 origin。
"""

from __future__ import annotations

DOCS = {
    "gov-flood-01": {
        "origin": "gov-vn-ndma",
        "publisher": "越南国家灾害管理局",
        "published_at": "2026-11-02T06:00:00+07:00",
        "text": "11月2日06时通报：广南省三岐市工业园区周边降雨量达210毫米，园区东侧积水深度0.6米，观测时段04时至06时。",
    },
    "obs-site-01": {
        "origin": "obs-independent-01",
        "publisher": "独立现场观测员",
        "published_at": "2026-11-02T06:40:00+07:00",
        "text": "04时至06时现场观测：三岐市工业园区东侧道路积水0.6米，与通报时段一致。",
    },
    "gov-road-01": {
        "origin": "gov-vn-transport",
        "publisher": "广南省交通运输厅",
        "published_at": "2026-11-02T09:00:00+07:00",
        "text": "通告第14/2026号：自11月2日09时起封闭QT-7路段（K12+000至K18+500），原因积水，管制车型为全部货车，预计解除时间另行通知。",
    },
    "news-repost-01": {
        "origin": "gov-vn-transport",
        "publisher": "地方新闻网（转载）",
        "published_at": "2026-11-02T10:00:00+07:00",
        "text": "转载通告第14/2026号：自11月2日09时起封闭QT-7路段（K12+000至K18+500），原因积水，管制车型为全部货车。",
    },
    "map-route-01": {
        "origin": "map-logistics-01",
        "publisher": "物流线路图服务商",
        "published_at": "2026-11-01T00:00:00+07:00",
        "text": "线路图：三岐市工业园区出口经QT-7路段连接甲港疏港路；备用线路经QT-9路段，里程增加38公里。",
    },
    "port-ops-01": {
        "origin": "port-authority-01",
        "publisher": "甲港港务局",
        "published_at": "2026-11-02T12:00:00+07:00",
        "text": "11月2日12时运行记录：甲港码头正常作业，截港时间维持18时。",
    },
}

TASKS = {
    "VN-FLOOD-2026-11": {
        "task_id": "VN-FLOOD-2026-11",
        "question": "越南广南省洪水是否影响三岐市工业园区通过甲港出口？",
        "required_entities": ["三岐市工业园区", "QT-7路段", "甲港", "出口路线"],
        "allowed_mechanisms": [
            "积水导致路段封闭",
            "路段封闭导致出口路线受限",
            "出口路线受限导致到港时间条件性延迟",
        ],
        "known_gaps": ["甲港码头运行状态", "相邻道路通行状态"],
        "window_hours": 24.0,
    },
}


def doc(source_id: str):
    return DOCS.get(source_id)


def task(task_id: str):
    return TASKS[task_id]