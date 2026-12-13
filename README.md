# 阿衡剪辑工位 · 公开代码审阅版

2026-12-13 · 本机生产源码快照。适合静态审阅流程、算法和模块依赖。开发中的参考自动选择实验与正式生产分开维护。

## 阅读顺序

1. [任务登记](scripts/content_package_gate.py) → [制作流程](scripts/aheng_workflow.py) → [阶段约束](scripts/aheng_stage_contracts.py)。关注如何保留原任务和已确认的声音、时长及素材。
2. [材料](scripts/aheng_materials.py) → [写作](scripts/aheng_copy_authoring.py) → [编导](scripts/aheng_direction.py)。核对真人话轮与配音、原文参考、剪辑要求如何分开处理。
3. [选镜](scripts/semantic_visual_selection.py) → [区间分配](scripts/aheng_interval_binding.py) → [实际画面](scripts/aheng_visible_arrangement.py)。关注同一素材时间段的重复使用、构图与镜头连贯性。
4. [剪辑模型](scripts/aheng_editing_model.py) → [执行](scripts/aheng_execution.py) → [剪映计划](scripts/jianying/plan_builder.py)。重点审阅字幕、花字、音乐与音效的时钟和空间关系。
5. [训练构建](scripts/build_aheng_editing_training.py) 与 [模型路由](scripts/aheng_trained_editing.py) 用于核对训练和真实生产之间的差异。

## 脱敏范围

此版本保留 Python 主流程和控制结构。生成时重新格式化代码，移除注释及文档字符串，替换配置、路径、提示词、部分业务常量和正则表达式。REDACTED 表示占位。原始素材、工程、账号、权重、业务记录、第三方依赖与私有提交历史均保留在内部。此版本仅供静态代码审阅，运行和效果验证使用内部环境。

反馈请附文件路径、函数、触发条件与预期改进。
