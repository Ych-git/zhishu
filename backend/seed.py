"""数据库种子数据 — 创建所有表 + 测试用户 + 知识库分类与文章

知识库分类与故障诊断工作流的 6 个 category 枚举严格对齐。
"""

import asyncio
import sys

from app.models.base import Base
# 导入所有模型以注册到 Base.metadata
from app.user.models import User, EngineerProfile  # noqa: F401
from app.ticket.models import ServiceTicket, TicketLog, TicketComment, TicketRating, AuditLog  # noqa: F401
from app.quotation.models import ServiceQuotation  # noqa: F401
from app.order.models import ServiceOrder, PaymentRecord  # noqa: F401
from app.knowledge.models import KnowledgeCategory, KnowledgeArticle  # noqa: F401
from app.file.models import FileAttachment  # noqa: F401
from app.ai.models import AITask  # noqa: F401
from app.knowledge.candidate_models import KnowledgeCandidate  # noqa: F401
from app.outbox.models import OutboxEvent  # noqa: F401
from app.auth.utils import hash_password


# 知识库 6 大分类 — 与故障诊断工作流 category enum 完全一致
CATEGORIES = [
    {"name": "系统故障-数据库异常", "sort": 1},
    {"name": "系统故障-中间件异常", "sort": 2},
    {"name": "网络故障-连通性问题", "sort": 3},
    {"name": "硬件故障-服务器资源", "sort": 4},
    {"name": "操作问题-配置错误",     "sort": 5},
    {"name": "应用故障-代码逻辑",     "sort": 6},
]

# 种子文章 — 每分类 2 篇，内容精简但包含问题现象/排查步骤/解决方案/注意事项四段式
ARTICLES = {
    "系统故障-数据库异常": [
        {
            "title": "MySQL慢查询导致服务响应超时-处理指南",
            "content": (
                "### 问题现象\n用户反馈页面加载缓慢，部分接口响应超过10秒。数据库监控CPU持续>80%，错误日志出现Lock wait timeout。\n\n"
                "### 排查步骤\n1. 开启慢查询日志：SET GLOBAL slow_query_log=ON; SET GLOBAL long_query_time=1\n"
                "2. 分析慢查询日志：mysqldumpslow -s t -t 20 /var/log/mysql/slow.log\n"
                "3. 执行SHOW PROCESSLIST查看当前运行的查询\n"
                "4. 使用EXPLAIN分析问题SQL的执行计划，检查全表扫描和索引失效\n\n"
                "### 解决方案\n1. 为WHERE/JOIN/ORDER BY字段创建合适索引，执行ANALYZE TABLE\n"
                "2. 避免SELECT *，大表分页使用游标方式，子查询改为JOIN\n"
                "3. 调整连接池max_connections和wait_timeout参数\n"
                "4. 将报表类查询指向只读从库，主库仅处理事务写入\n"
                "5. 紧急止血：KILL长时间运行的慢查询\n\n"
                "### 注意事项\n- ALTER TABLE添加索引可能锁表，建议使用pt-online-schema-change\n- 索引不是越多越好，每个索引都会增加写入开销\n- 修改配置后需要重启MySQL服务"
            ),
            "tags": ["MySQL", "慢查询", "索引优化", "数据库"],
        },
        {
            "title": "Redis连接池耗尽-故障排查手册",
            "content": (
                "### 问题现象\n应用日志大量出现redis.exceptions.ConnectionError，客户端请求响应超时并返回HTTP 500。"
                "Redis监控显示connected_clients接近maxclients上限。\n\n"
                "### 排查步骤\n1. 执行CLIENT LIST查看当前连接数及来源IP\n"
                "2. 执行INFO clients查看connected_clients和blocked_clients\n"
                "3. 检查应用端连接池配置：max_connections、timeout、max_idle参数\n"
                "4. 排查业务代码中未正确释放连接的情况\n"
                "5. 执行SLOWLOG GET 100排查慢查询阻塞\n\n"
                "### 解决方案\n1. 应急：临时调高maxclients（CONFIG SET maxclients 20000）\n"
                "2. 应用层：连接池max_connections从默认50扩大到200，增加空闲超时回收\n"
                "3. 代码审查：确保所有Redis操作使用try-finally释放连接\n"
                "4. 长期：引入连接池监控告警，设置80%水位预警\n\n"
                "### 注意事项\n- 修改maxclients前确认服务器内存充足（每客户端约1MB）\n- 连接池变更需在低峰期执行\n- 同时排查是否有慢查询导致连接堆积"
            ),
            "tags": ["Redis", "连接池", "超时", "数据库"],
        },
    ],
    "系统故障-中间件异常": [
        {
            "title": "RabbitMQ消息积压-应急处理方案",
            "content": (
                "### 问题现象\nRabbitMQ管理界面显示队列Ready消息数持续增长超过10000，消费者处理速度远低于生产者投递速度，"
                "消息消费延迟从毫秒级上升到分钟级。\n\n"
                "### 排查步骤\n1. 登录管理控制台查看Queues页面确认积压队列和消息量\n"
                "2. rabbitmqctl list_consumers确认消费者连接状态\n"
                "3. 查看消费者日志排查Nack→重新入队的死循环\n"
                "4. 确认Prefetch Count设置是否合理\n"
                "5. rabbitmqctl list_queues name messages_unacknowledged检查未ACK消息\n\n"
                "### 解决方案\n1. 紧急扩容：临时增加消费者实例数量快速消费\n"
                "2. 设置prefetch_count=50避免单消费者一次拉取过多消息\n"
                "3. 配置x-dead-letter-exchange将失败消息转移至死信队列\n"
                "4. 设置合理的消息TTL，超时自动清理\n"
                "5. 按优先级拆分队列，核心业务单独队列优先消费\n\n"
                "### 注意事项\n- 增加消费者前确认下游服务能承受瞬时流量\n- 死信队列需配套监控和人工处理流程\n- 消息持久化消耗磁盘IO，按需开启"
            ),
            "tags": ["RabbitMQ", "消息队列", "积压", "中间件"],
        },
        {
            "title": "Elasticsearch集群索引异常-排查与修复",
            "content": (
                "### 问题现象\nES集群健康状态Yellow或Red，搜索接口返回search_phase_execution_exception，"
                "Kibana监控JVM堆内存>90%，数据写入变慢。\n\n"
                "### 排查步骤\n1. GET _cluster/health查看status和unassigned_shards\n"
                "2. GET _cat/indices?v&health=red定位Red状态索引\n"
                "3. GET _cluster/allocation/explain分析未分配分片原因\n"
                "4. GET _cat/allocation?v检查节点磁盘使用率\n"
                "5. GET _nodes/stats/jvm排查Full GC频率\n\n"
                "### 解决方案\n1. 磁盘满：清理旧索引或扩容，ES在磁盘>85%时拒绝分配新分片\n"
                "2. POST _cluster/reroute?retry_failed=true重新分配失败分片\n"
                "3. 减少不必要副本，单分片不超过50GB\n"
                "4. JVM堆设为物理内存50%但不超过32GB\n"
                "5. 配置ILM自动滚动策略，按时间或大小归档旧索引\n\n"
                "### 注意事项\n- 修改副本数会立即触发分片复制影响性能\n- 不要同时重启多个节点\n- 定期清理.monitoring-*系统索引"
            ),
            "tags": ["Elasticsearch", "索引异常", "集群", "中间件"],
        },
    ],
    "网络故障-连通性问题": [
        {
            "title": "DNS解析失败-网络故障排查流程",
            "content": (
                "### 问题现象\n应用日志出现UnknownHostException或Name or service not known，服务间调用失败，"
                "部分域名解析正常但特定域名解析失败。\n\n"
                "### 排查步骤\n1. nslookup/dig验证DNS解析是否正常\n"
                "2. 检查/etc/resolv.conf中DNS服务器配置\n"
                "3. systemctl status systemd-resolved确认解析服务状态\n"
                "4. 检查/etc/hosts是否有错误域名绑定\n"
                "5. traceroute验证到DNS服务器网络链路\n\n"
                "### 解决方案\n1. 切换nameserver为可靠DNS（114.114.114.114或8.8.8.8）\n"
                "2. /etc/hosts添加核心服务IP-域名映射兜底\n"
                "3. 刷新DNS缓存：systemctl restart systemd-resolved\n"
                "4. 确认防火墙允许UDP 53端口出站\n"
                "5. 添加DNS解析可用性监控告警\n\n"
                "### 注意事项\n- 修改resolv.conf前备份原文件\n- 生产环境DNS应配置主备两个以上\n- hosts文件兜底需定期维护"
            ),
            "tags": ["DNS", "域名解析", "网络故障", "防火墙"],
        },
        {
            "title": "Nginx反向代理502 Bad Gateway-排障手册",
            "content": (
                "### 问题现象\n客户端返回HTTP 502，Nginx错误日志出现connect() failed (111: Connection refused) while connecting to upstream，"
                "间歇性502高峰时频繁出现。\n\n"
                "### 排查步骤\n1. ps aux | grep检查后端应用进程状态\n"
                "2. netstat -tlnp确认后端端口是否监听\n"
                "3. tail -100 /var/log/nginx/error.log查看错误日志\n"
                "4. curl http://127.0.0.1:<端口>/health测试后端直连\n"
                "5. 检查proxy_read_timeout和proxy_connect_timeout配置\n\n"
                "### 解决方案\n1. 后端不可用：重启应用确保端口正常监听\n"
                "2. 增加proxy_read_timeout到120s，proxy_connect_timeout到10s\n"
                "3. 增加upstream keepalive连接数至100-500\n"
                "4. 配置请求限流防止瞬时流量打垮后端\n"
                "5. 配置health_check主动探测后端，自动摘除不健康节点\n\n"
                "### 注意事项\n- 修改Nginx配置后务必nginx -t语法检查\n- keepalive值根据后端最大连接数配置\n- 80%的502是后端直接挂了，优先检查后端进程"
            ),
            "tags": ["Nginx", "502", "反向代理", "负载均衡"],
        },
    ],
    "硬件故障-服务器资源": [
        {
            "title": "Linux磁盘IO瓶颈-性能诊断与优化",
            "content": (
                "### 问题现象\n系统Load Average持续高于CPU核数，top显示%iowait>30%，应用日志写文件超时，"
                "文件上传和报表导出等IO密集操作缓慢。\n\n"
                "### 排查步骤\n1. iostat -x 1查看磁盘整体IO，关注%util和await\n"
                "2. iotop -o定位高IO进程\n"
                "3. df -h检查分区使用率是否超过90%\n"
                "4. df -i检查inode是否用尽（小文件过多场景）\n"
                "5. mount查看文件系统类型和挂载选项\n\n"
                "### 解决方案\n1. 压缩归档超过30天的旧日志，删除无用临时文件\n"
                "2. 将高频读写目录迁移到SSD\n"
                "3. SSD使用noop调度器，HDD使用deadline\n"
                "4. 挂载时添加noatime,nodiratime减少元数据写入\n"
                "5. 应用层：日志异步写入、数据库批量提交\n\n"
                "### 注意事项\n- 磁盘扩容前先备份重要数据\n- noatime适用于绝大多数场景\n- 区分吞吐量瓶颈还是IOPS瓶颈，优化方向不同"
            ),
            "tags": ["Linux", "磁盘IO", "性能优化", "服务器"],
        },
        {
            "title": "服务器CPU过载-应急排查与调优",
            "content": (
                "### 问题现象\n系统Load Average飙升超过CPU核数2倍以上，top显示用户态或内核态CPU接近100%，"
                "服务响应严重变慢甚至无响应。\n\n"
                "### 排查步骤\n1. top查看CPU使用率和load average\n"
                "2. ps aux --sort=-%cpu | head -20定位高CPU进程\n"
                "3. perf top或strace追踪进程内部热点\n"
                "4. vmstat 1观察上下文切换和中断频率\n"
                "5. 检查是否有定时任务/批处理在高峰期触发\n\n"
                "### 解决方案\n1. 紧急：nice/renice调整进程优先级，或暂时kill非关键进程\n"
                "2. 扩容：增加CPU核心或横向扩展实例\n"
                "3. 优化：定位热点代码优化循环/算法复杂度\n"
                "4. 限流：对请求入口做QPS限流保护\n"
                "5. 异步化：将同步阻塞操作改为异步非阻塞\n\n"
                "### 注意事项\n- 扩容前先确认是CPU瓶颈还是等待IO\n- 限流需配合熔断降级避免雪崩\n- 监控CPU使用率趋势设定告警阈值"
            ),
            "tags": ["CPU", "过载", "性能优化", "服务器"],
        },
    ],
    "操作问题-配置错误": [
        {
            "title": "SSL证书过期导致HTTPS服务不可用-应急处理",
            "content": (
                "### 问题现象\n浏览器访问提示NET::ERR_CERT_DATE_INVALID或连接不是私密连接，"
                "后端服务调用返回SSLHandshakeException，API接口全部无法通过HTTPS访问。\n\n"
                "### 排查步骤\n1. 浏览器查看证书详情确认过期时间\n"
                "2. openssl s_client -connect <域名>:443 -servername <域名> | openssl x509 -noout -dates\n"
                "3. 检查证书管理平台的自动续期任务是否正常运行\n"
                "4. 确认CDN/反向代理层证书与源站是否一致\n"
                "5. openssl s_client -showcerts检查中间证书链完整性\n\n"
                "### 解决方案\n1. 紧急：下载新证书替换Nginx/Apache证书文件后reload\n"
                "2. 配置certbot或acme.sh定时任务过期前30天自动续期\n"
                "3. 添加证书过期监控（Prometheus Blackbox Exporter）\n"
                "4. CDN和源站证书分开管理，CDN过期时先切换CDN证书\n\n"
                "### 注意事项\n- 更新证书后务必重启相关服务使新证书生效\n- 通配符证书注意所有子域名兼容性\n- 建议将证书到期时间维护在运维日历中提前一个月处理"
            ),
            "tags": ["SSL", "HTTPS", "证书", "安全"],
        },
        {
            "title": "应用环境配置漂移-统一配置管理方案",
            "content": (
                "### 问题现象\n测试环境功能正常但生产环境异常，同一配置在不同环境表现不一致，"
                "手动修改配置导致不可追溯的变更。\n\n"
                "### 排查步骤\n1. 对比各环境配置文件差异（diff或配置中心difftool）\n"
                "2. 检查环境变量覆盖是否有遗漏（env | grep关键变量）\n"
                "3. 审查最近配置变更记录（Git log或审计日志）\n"
                "4. 在各环境执行相同的健康检查脚本对比输出\n"
                "5. 确认是否有硬编码的配置值绕过配置中心\n\n"
                "### 解决方案\n1. 统一配置中心管理（Apollo/Nacos/Consul）替代本地配置文件\n"
                "2. 配置变更走审批流程并自动记录审计\n"
                "3. 所有环境使用同一套配置模板，仅差异项通过环境变量注入\n"
                "4. 敏感配置（密码/密钥）统一使用Vault等密钥管理服务\n"
                "5. 发布流水线加入配置一致性校验环节\n\n"
                "### 注意事项\n- 配置中心迁移需渐进式，不能一次性替换所有配置\n- 敏感信息不要在配置文件中明文存储\n- 配置变更需通知相关团队避免信息孤岛"
            ),
            "tags": ["配置管理", "环境", "DevOps", "运维"],
        },
    ],
    "应用故障-代码逻辑": [
        {
            "title": "JVM内存溢出OOM-Java应用故障排查",
            "content": (
                "### 问题现象\n应用进程被操作系统Kill（dmesg出现Out of memory），日志出现java.lang.OutOfMemoryError: Java heap space，"
                "GC日志Full GC频繁且每次回收后内存无明显下降。\n\n"
                "### 排查步骤\n1. free -m确认系统层面内存是否耗尽\n"
                "2. jmap -dump:live,format=b,file=heap.hprof <pid>获取heap dump\n"
                "3. jstat -gcutil <pid> 1000查看各区域使用率\n"
                "4. 使用MAT或JProfiler按Retained Heap排序找出大对象\n"
                "5. jstack导出线程快照排查线程泄漏\n\n"
                "### 解决方案\n1. 紧急恢复：-Xmx扩容堆内存并重启（确认服务器有足够物理内存）\n"
                "2. 内存泄漏修复：定位静态集合无限增长、ThreadLocal未清理等代码问题\n"
                "3. GC调优：切换为G1GC（-XX:+UseG1GC），设置MaxGCPauseMillis=200\n"
                "4. 排查堆外内存：检查DirectByteBuffer使用量\n"
                "5. 限流保护：增加请求限流和降级避免瞬时超载\n\n"
                "### 注意事项\n- Heap dump导出期间应用暂停，生产慎用dump:live\n- -Xmx不超过物理内存75%为OS和堆外内存预留空间\n- 重启只能暂时解决，需从heap dump找到根因"
            ),
            "tags": ["Java", "OOM", "内存泄漏", "JVM"],
        },
        {
            "title": "Docker容器频繁重启-诊断与修复",
            "content": (
                "### 问题现象\ndocker ps显示容器状态Restarting且重启次数持续增加，应用日志无明确业务异常容器直接退出，"
                "系统资源充足但容器OOMKilled。\n\n"
                "### 排查步骤\n1. docker inspect --format '{{.State.Error}}'和{{.State.OOMKilled}}查看退出原因\n"
                "2. docker logs --tail=200查看最后几行输出\n"
                "3. docker inspect | grep -A5 Memory确认内存限制是否过小\n"
                "4. journalctl -u docker -n 100或dmesg | grep -i oom\n"
                "5. docker inspect | grep -A10 Health确认健康检查参数\n\n"
                "### 解决方案\n1. 内存不足：增加容器内存限制（-m 512m→-m 2g）\n"
                "2. 启动失败：检查ENTRYPOINT/CMD脚本语法，用tail -f /dev/null调试\n"
                "3. 健康检查过严：放宽--health-retries和--health-interval\n"
                "4. 信号处理：应用中正确处理SIGTERM实现优雅关闭\n"
                "5. 重启策略：--restart=on-failure:5限制重启次数\n\n"
                "### 注意事项\n- 修改健康检查后需重新创建容器\n- OOMKilled=true说明内存限制过小而非代码泄漏\n- 频繁重启容器应及时摘除流量"
            ),
            "tags": ["Docker", "OOM", "重启", "容器"],
        },
    ],
}


async def seed():
    from app.shared.database import engine, async_session_factory

    # 建表
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as session:
        from sqlalchemy import select, func

        # ---- 系统虚拟用户 ----
        sys_user = await session.execute(select(User).where(User.id == "system"))
        if not sys_user.scalar_one_or_none():
            session.add(User(
                id="system", username="system", real_name="系统",
                password_hash="-", role="admin", status=1,
            ))
            await session.flush()
        await session.commit()

        # ---- 测试用户（已存在则跳过） ----
        existing = await session.execute(select(User).where(User.id != "system").limit(1))
        if not existing.scalar_one_or_none():
            customer = User(
                username="customer1", real_name="测试客户",
                password_hash=await hash_password("Test123456"), role="customer",
                phone="13800000001", email="customer@zhishu.test",
            )
            session.add(customer)

            eng1 = User(
                username="engineer1", real_name="张工",
                password_hash=await hash_password("Test123456"), role="engineer",
                phone="13800000002", email="engineer@zhishu.test",
            )
            session.add(eng1)
            await session.flush()
            session.add(EngineerProfile(
                user_id=eng1.id,
                skill_tags='["Redis","MySQL","Linux","网络故障"]',
                level="二线", total_resolved=120, avg_resolve_time=45, current_load=2, rating=4.8,
            ))

            eng2 = User(
                username="engineer2", real_name="王工",
                password_hash=await hash_password("Test123456"), role="engineer",
                phone="13800000003", email="engineer2@zhishu.test",
            )
            session.add(eng2)
            await session.flush()
            session.add(EngineerProfile(
                user_id=eng2.id,
                skill_tags='["数据库","Python","Windows","硬件"]',
                level="一线", total_resolved=45, avg_resolve_time=120, current_load=0, rating=4.2,
            ))

            admin = User(
                username="admin1", real_name="李管理",
                password_hash=await hash_password("Test123456"), role="admin",
                phone="13800000004", email="admin@zhishu.test",
            )
            session.add(admin)
            await session.commit()
            print("测试用户创建完成！")
            print(f"  客户: customer1 / Test123456")
            print(f"  工程师: engineer1 / Test123456")
            print(f"  工程师2: engineer2 / Test123456")
            print(f"  管理员: admin1 / Test123456")

        # ---- 知识库分类（幂等：按名称查已存在则跳过） ----
        cat_count = 0
        for c in CATEGORIES:
            stmt = select(KnowledgeCategory).where(KnowledgeCategory.name == c["name"])
            r = await session.execute(stmt)
            if not r.scalar_one_or_none():
                session.add(KnowledgeCategory(name=c["name"], sort=c["sort"], status=1))
                cat_count += 1
        await session.commit()
        print(f"\n知识库分类: {cat_count} 个新建")

        # ---- 知识库文章（幂等：按标题查已存在则跳过） ----
        art_count = 0
        for cat_name, articles in ARTICLES.items():
            # 找对应分类 ID
            stmt = select(KnowledgeCategory).where(KnowledgeCategory.name == cat_name)
            r = await session.execute(stmt)
            cat = r.scalar_one_or_none()
            if not cat:
                continue  # 分类不存在则跳过

            for a in articles:
                stmt = select(KnowledgeArticle).where(KnowledgeArticle.title == a["title"])
                r = await session.execute(stmt)
                if not r.scalar_one_or_none():
                    session.add(KnowledgeArticle(
                        title=a["title"], content=a["content"],
                        category_id=cat.id, tags=a.get("tags", []),
                        author_id="system", status=1, view_count=0,
                    ))
                    art_count += 1
        await session.commit()
        print(f"知识库文章: {art_count} 篇新建")

        from app.outbox import OutboxService

        pending_articles = list((await session.scalars(
            select(KnowledgeArticle).where(
                KnowledgeArticle.status == 1,
                KnowledgeArticle.index_status == "pending",
            )
        )).all())
        outbox = OutboxService(session)
        for article in pending_articles:
            await outbox.add(
                "knowledge.index_article",
                {"article_id": article.id, "version": article.current_version},
                f"knowledge.index_article:{article.id}:{article.current_version}",
            )
        await session.commit()
        print(f"向量索引任务: {len(pending_articles)} 个待处理")
        print()

        # 统计
        total_cats = (await session.execute(select(func.count(KnowledgeCategory.id)))).scalar() or 0
        total_arts = (await session.execute(select(func.count(KnowledgeArticle.id)))).scalar() or 0
        print(f"知识库现状: {total_cats} 个分类, {total_arts} 篇文章")
        print("种子数据完成！")

    await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(seed())
    except Exception as e:
        print(f"种子数据创建失败（需要 MySQL 运行）：{e}", file=sys.stderr)
        sys.exit(1)
