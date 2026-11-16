"""Original synthetic campus notices. Never represented as real events."""
from datetime import datetime, timedelta
from .core import TZ, rule_analysis


def seed(store):
    with store.connect() as db:
        if db.execute("SELECT count(*) AS total FROM items WHERE demo=1").fetchone()["total"]:
            return {"added": 0, "message": "演示资料已存在，没有重复添加"}
    today = datetime.now(TZ).replace(hour=18, minute=0, second=0, microsecond=0)
    def dt(days, hour=18):
        return (today + timedelta(days=days)).replace(hour=hour)
    def zh(d):
        return d.strftime("%Y年%m月%d日 %H:%M")
    definitions = [
        ("校园创意编程挑战赛 · 用代码解决身边的小事", "比赛", "群消息", 2,
         f"校园创意编程挑战赛报名通知\n\n面向全体在校学生，可个人或组队参与。作品须能实际运行，并包含完整代码、开发文档和演示视频。\n\n报名截止：{zh(dt(2))}\n材料提交截止：{zh(dt(10, 22))}\n主办方：校园创新实践中心（虚构）\n\n请准备作品名称、100字简介和代码仓库地址。报名后关注后续作品展示安排。\n\n【演示资料】本通知为原创合成案例，不对应真实活动。"),
        ("从灵感到原型：AI 产品设计公开课", "讲座", "校园网页", 4,
         f"从灵感到原型：AI 产品设计公开课\n\n本次分享围绕需求访谈、快速原型和用户反馈，结合校园工具案例，讨论怎样把一个想法变成可用的产品。\n\n报名截止：{zh(dt(4, 12))}\n讲座时间：{zh(dt(5, 19))}\n地点：图书馆二楼报告厅\n主办方：学生技术社（虚构）\n\n报名方式：在校内活动平台搜索本讲座名称。建议携带电脑，现场有原型练习。\n\n【演示资料】原创合成案例，不对应真实活动。"),
        ("周末旧书交换计划：给好书一个新去处", "活动", "海报摘录", 6,
         f"周末旧书交换计划\n\n带上你想分享的书，在校园里遇见下一位读者。每人可带1—5本保存完好的图书，现场交换或捐赠。\n\n志愿者报名截止：{zh(dt(6))}\n活动时间：{zh(dt(7, 10))}\n地点：学生活动中心一层\n主办方：校园公益社（虚构）\n\n请在书中夹一张留言卡，写下推荐它的理由。\n\n【演示资料】原创合成案例，不对应真实活动。"),
        ("数据可视化作品征集：看见校园的一天", "比赛", "RSS 订阅", 8,
         f"数据可视化作品征集\n\n围绕校园生活中的一个具体问题，用原创或获得授权的数据制作一件可视化作品。静态图表与交互网页均可。\n\n提交截止：{zh(dt(8, 23))}\n提交材料：作品、数据来源说明、复现步骤。\n评选关注信息表达、图表准确性与视觉设计。\n\n【演示资料】原创合成案例，不对应真实活动。"),
        ("校园摄影漫步 · 留住秋日的颜色", "活动", "群消息", 3,
         f"校园摄影漫步\n\n面向摄影爱好者，不限设备。路线覆盖教学区、湖边步道和校园老建筑，分享构图和光线观察技巧。\n\n报名截止：{zh(dt(3, 12))}\n集合时间：{zh(dt(4, 15))}\n地点：图书馆正门\n\n雨天另行通知，建议穿舒适的鞋。\n\n【演示资料】原创合成案例，不对应真实活动。"),
        ("分享会资料：怎样写一份可复现的 README", "讲座", "文件导入", None,
         "怎样写一份可复现的 README\n\n一份好的项目说明应包含：项目目标、使用场景、环境要求、安装和启动步骤、配置说明、已知限制。\n\n推荐从一台全新电脑的视角检查启动过程。不要把密钥写进仓库，也不要省略初始化数据的步骤。第三方资源和 AI 使用应如实声明。\n\n这是一份可稍后阅读的资料，没有待办截止时间。\n\n【演示资料】原创合成案例。"),
        ("创客空间开放日：预约你的第一次原型制作", "活动", "校园网页", 1,
         f"创客空间开放日\n\n介绍激光切割、3D打印和电子原型设备的基本使用流程。首次参与者需要完成现场安全培训。\n\n预约截止：{zh(dt(1, 20))}\n活动时间：{zh(dt(2, 14))}\n地点：工程实践楼创客空间\n\n每场人数有限，请按预约时段到场。\n\n【演示资料】原创合成案例，不对应真实活动。"),
        ("关于本周社团活动时间调整的说明", "其他", "群消息", None,
         "关于本周社团活动时间调整的说明\n\n原定本周五的技术交流会因场地原因调整到下周，具体日期和报名方式将另行通知。请不要根据旧海报中的时间前往。\n\n本通知未提供具体年份、日期和时刻，应等待正式更新，不应自动创建截止提醒。\n\n【演示资料】原创合成案例，用于检验相对时间与变更通知的处理。"),
    ]
    for index, (title, cat, source, days, content) in enumerate(definitions):
        analysis = rule_analysis(content, title)
        item = store.create({"title": title, "content": content, "category": cat, "source": "演示 · " + source,
                             "tags": [cat, "校园生活"] if cat != "其他" else ["通知更新"], "analysis": analysis, "demo": True})
        if days is not None:
            suggested = analysis["tasks"][0]
            store.create_task(item["id"], {"title": "提交作品材料" if index == 3 else "完成报名 / 预约",
                              "due_at": suggested["due_at"], "evidence": suggested["evidence"]})
        if index in (0, 1):
            store.update(item["id"], {"revision": item["revision"], "starred": True})
        if index == 5:
            store.update(item["id"], {"revision": item["revision"], "status": "archived"})
    return {"added": len(definitions), "message": "已添加 8 条原创演示资料；时间相对今天生成"}
