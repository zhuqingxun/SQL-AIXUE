---
title: "rpiv-loop 出口标准强化: 任务完成必须包含端到端真实测试"
type: todo
status: open
priority: high
created_at: 2026-04-12T00:45:00
updated_at: 2026-04-12T00:45:00
---

# rpiv-loop 出口标准强化: 任务完成必须包含端到端真实测试

## 任务描述

当前 `/rpiv-loop:biubiubiu` 和 `/rpiv-loop:execute` 的出口标准以"pytest 全绿 + 代码审查通过"作为完成门槛。这存在严重问题:单元测试和集成测试(即使是 DB 集成)只能验证代码逻辑正确性,**不能验证功能正确性**——代码"可 import / 可 pytest 通过"不等于"用户拿到手能用"。

本次 SQL-AIXUE 用户账号功能交付时,团队以 "186 passed / 0 failed" 为通过证据生成了交付报告,但实际上从未:

- 启动过 `uvicorn` dev server
- 在浏览器中打开过前端页面
- 走通过任何一个 PRD 中列出的用户故事
- 跑通过前后端的真实联调(localStorage/hash 路由/CORS/静态文件挂载/DOM 渲染等)

全局 CLAUDE.md 已经明确要求"前端变更必须启动 dev server 在浏览器里使用后再报告完成",但 rpiv-loop 的团队流程里没有把这条强制化,导致 agent 按"pytest 全绿"就下结论。

本次相当于把一个未验证能用的系统交给用户——这是必须修补的质量风险。

## 涉及文件

`D:\CODE\plugins\rpiv-loop\skills\` 下相关 skill 文件:

- `biubiubiu/SKILL.md` — 团队协作出口标准(阶段 4 门禁 3)
- `execute/SKILL.md` — 单人执行模式的完成标准
- `validation/code-review/SKILL.md` — 审查清单是否包含"真实运行"要求
- 可能需要新建: `validation/smoke-test/SKILL.md` 或类似专门的 E2E 冒烟 skill

## 完成标准

1. **biubiubiu 门禁 3 增加"真实环境冒烟"强制项**:
   - 必须启动项目的真实 dev server(Python/Node/Docker 等,根据项目类型)
   - 必须通过浏览器或 curl/playwright 走通 PRD 用户故事(或 SKILL 文件中新增的"冒烟清单")
   - QA 或 Leader 明确输出冒烟报告(截图 / 页面文本 / 网络请求日志之一)
   - 所有 P0 用户故事至少走通 1 次,任何失败都算未通过门禁

2. **execute 阶段同样强制**:
   - 单 Dev 模式下,Plan 的 validation 命令清单必须包含"启动服务 + 浏览器访问 + 基本操作"步骤
   - Dev 在 `TaskUpdate completed` 之前必须亲自走通,不能以"代码可 import"代替

3. **新增一个"冒烟测试"产出物规范**:
   - 文件: `rpiv/validation/smoke-test-{feature-name}.md`
   - 内容: 用户故事勾选表 + 每个故事的实际操作截图/文本/命令输出
   - 作为交付报告的必读依赖,未完成则 T11 不解锁

4. **交付报告模板增加"E2E 冒烟结果"章节**,与"单元/集成测试"分开列出;缺失该章节的交付报告视为不完整

5. **验证方式**:
   - 在任意一个有前端的新项目上跑一次 `/rpiv-loop:biubiubiu`,确认 agent 真的会启动服务、打开浏览器、走用户故事
   - 如果 agent 跳过该步骤,说明 SKILL.md 的强制语气不够

## 备注

### 记录位置说明

本 todo 保存在 `D:\CODE\SQL-AIXUE\rpiv\todo\`(当前会话工作目录),但**目标修改位于 `D:\CODE\plugins\rpiv-loop\`**。后续处理时需要切换到 plugins 项目,不要在 SQL-AIXUE 目录改 skill 文件。

### 本次事件的具体证据

- **任务**: SQL-AIXUE 用户账号管理与学情追踪
- **团队汇报**: "186 passed, 6 skipped, 0 failed, 3 轮审查通过,QA 验收通过"
- **实际缺失**: 从未启动 uvicorn、从未打开浏览器、10 个用户故事 0 个手测走通
- **Leader 生成了交付报告并归档过程文件后,用户质疑才暴露**

用户原话:"你是否已经完成了本地 web 环境的测试了?"——这种质疑不应该在交付后才出现,rpiv-loop 的门禁应该在门禁 3 就拦住。

### 非目标

- 不强制所有项目都必须有浏览器测试(CLI 工具、纯后端服务等例外),但必须有对应项目类型的真实运行验证(curl / CLI 调用等)
- 不要求自动化 playwright(可以是可选项),但至少要有手动或脚本化的真实调用记录

### 临时补救(针对 SQL-AIXUE 本次交付)

在 rpiv-loop 本身修补之前,本次 SQL-AIXUE 的交付需要补做一次真实 E2E 冒烟:启动 uvicorn → 浏览器走 10 个用户故事 → 补写 smoke-test 报告 → 更新交付报告状态。这一步单独追踪,不包含在本 todo 范围内。

## 参考

- 本次对话中用户的质疑: 第 N 条 "你是否已经完成了本地 web 环境的测试了?"
- 全局 CLAUDE.md 要求: "对于 UI 或前端更改,启动 dev server 并在浏览器中使用功能后再报告任务完成"
- 相关 skill 路径: `D:\CODE\plugins\rpiv-loop\skills\biubiubiu\SKILL.md`(步骤 6 交付 checklist 处)
