# 阿衡剪辑工位 · 公开代码审阅版

[P0 完整声画模仿进度](TRAINING-FEEDBACK-20261214.md) 两条已导出并通过技术检查，24 句分别落了音效、画效和特色字幕。原作逐镜仿作、自动复跑、成片和未放行权重见报告。

## 最新进度 · 常规餐饮整片训练

[当前计划、实测与待验项目](TRAINING-FEEDBACK-20261214.md) · [写手入口修订 6a21251](https://github.com/L-iquor/aheng-jianying-workbench-public/commit/6a21251eb0ebcd01efc62ac0c17456766561046d)

当前先做完整文案、选镜构图、调色、声音、逐句包装与整片迁移。脱口秀、心声和节目效果暂缓。第四家新店的原生导出按同一语音交换先后顺序复核。整片首选采用直接示范，对近似旧法两次一致 9 胜、1 负、2 平。单独学习候选对直接示范 5 胜、2 负、5 平。两组均为内部遮名比较。

2026-12-14 更新了 31 个源码文件，新增 6 个。这里是脱敏后的静态审阅副本。下列数字来自本地验证，示范素材、模型参数、客户工程和账号配置留在内部。

## 12 月 14 日的起点与审阅入口

| 任务 | 代码入口 | 已验证的范围与下一步 |
| --- | --- | --- |
| 重点字样式 | [选择器](scripts/aheng_title_transfer.py) 的 `observe`、`take`、`predict`、`compose` → [执行](scripts/aheng_execution.py) → [原生排版](scripts/jianying/plan_builder.py) 的 `select_reference_titles` | 用 5 部参考的 21 个短窗拟合轻量选择器，取样共 147 帧和 10.08 秒声音。现阶段针对一种重复使用的黄字样式。价格和人物反应完成跨项目草稿回读。凡无相符示范的字卡，沿用作者选择。 |
| 避脸与空间 | [主体采样](scripts/edit_plan_preflight.py) → [主体位置](scripts/aheng_caption_focus.py) → `fit_joint_native_ink` | 计算弹入峰值和分段字号占幅。实拍验证中一张反应字卡移至人脸左侧，一张价格字卡保留上方留白。重点复查跨切镜、移动人物和陌生动效。 |
| 文字与声音 | [原生时间轴](scripts/jianying/reiyo_frame_clock.py) → `_title_sound_anchor`、`_pulse_titles_on_realized_audio`、`_timed_title_sounds` | 以音效源片段入点和实际帧时钟对齐。同词关联的 9 张字卡最大偏差从 358.30 毫秒降到 26.67 毫秒。另 4 个报菜音由人选择，程序按提交的裁切参数落轨。以上为隔离草稿读数，正式导出和盲评尚待完成。 |
| 节目反应 | [时序](scripts/aheng_show_timing.py)、[听辨](scripts/aheng_show_perception.py)、[反应](scripts/aheng_show_comedy.py)、[成片编排](scripts/aheng_show_highlights.py) | 在现场反应不足的空隙选用本地现场笑声，按下一句时钟调整长度、音量和淡出。应继续验证原声已有笑声、观众接话和多人抢话。 |
| 选镜和调色 | [菜品画面](scripts/aheng_food_view.py)、[参考切点](scripts/aheng_reference_cut.py)、[构图](scripts/aheng_visual_options.py)、[换镜调色](scripts/reference_color.py) | 关注局部放大后的真实可见部分、镜头动作和换镜后的调色来源。按原素材区间验证，避免只检查候选编号。 |
| 训练和人工反馈 | [样本构建](scripts/build_aheng_editing_training.py)、[时机覆盖](scripts/train_aheng_editing_sft.py)、[推理分派](scripts/aheng_trained_editing.py)、[声画观察](scripts/aheng_expression_probe.py) | 分开统计已给落点的资源匹配、自主选择时机和已验收人工差异。检查具体调用是否加载参数并改变原生工程。 |
| 恢复及交付 | [工作流](scripts/aheng_workflow.py)、[剪映收口](scripts/jianying_native_finish.py)、[技术检查](scripts/technical_qa_cache.py) | 在切换窗口或更新索引前核实草稿身份，保留其他正在编辑的工程。 |

**新增字卡音轨登记校验。** [计划构建器](scripts/jianying/plan_builder.py) 保存实际帧时钟与源区间，[工程登记](scripts/content_package_gate.py) 按同一时间轴核对音轨、素材和裁切。两份隔离草稿分别通过正常回读，并拒绝缺段、错位、源区间错误、素材替换、类型错误和未知轨道。

**报菜字卡短音自动选择**  [选择器](scripts/aheng_title_transfer.py) 的 _menu_hit 复用人声和连续画面特征，对照两段实听混音及人工配对的本地音源。检查同段后续报菜、声音占位和素材身份，按人声电平限幅。自动迁移入口沿用重点字选择范围。三家店的历史计划中，一处自动加音，两处分别因已有声音和厨具语境跳过。加音样本在隔离双轨草稿回读时，短音起音与缩放峰值同刻。另做四处人工选音回放，移除指定音源后复现三处，炒锅现场声保留人工选择。

**颠锅声跟随实拍动作**  [连续画面分析](scripts/aheng_action_foley.py) 使用一个实听示范的九个运动采样点，以食材相对背景的运动确定回落位置。普通编排和云剪在选镜后调用，剪映构建时再核对时钟、音源和已有声音。一个实拍回放在隔离草稿的偏差约 5 毫秒，另一家店的单独留出镜头已核对动作。桌边说菜名没有触发这条规则。已有人工音效保留，其他烹饪动作待验证。

**套餐匹配与独立验证**  [参考筛选](scripts/aheng_offer_match.py) 逐个匹配套餐总价、人数、人均区间和菜品，保留整篇原话。42 篇候选缩至 5 篇，双人至三人餐和多人家宴分别匹配。[写手训练](scripts/train_aheng_writer_sft.py) 按原文和目标分组，屏蔽输入，只对成稿计算损失。亮亮样本 14 对训练，4 对留出，另隔离 3 对交叉样本。新权重需在陌生门店另行验证。脱敏副本供代码审阅，中文业务词、原始媒体、训练样本和模型权重保留在本地。

**口播开头对照**  写手训练增加可选参数 --compact-loss --opening-emphasis。训练时对成稿开头 48 个词元加权，留出评估仍逐词等权。两轮配置同时改变层数、学习率和训练轮数，无法把差异归因给单个改动。4 对留出的平均损失在第二次训练中从 3.8765 降至 3.7175，未作为默认生产权重。

**开头原话选择**  [原句排序](scripts/aheng_opening_choice.py) 在有价格依据的门店原话中寻找具体对照，保留完整原文和指定开头。排序训练使用 27 篇真实作品的句位和一条用户纠正。10 篇留出中的 20 次比较有 11 次首句排在前面，3 次同分。4 家实拍口播复核到写手输入。陌生门店成片盲评仍待完成。

**喜剧反应观察**  [连续观察](scripts/aheng_show_perception.py) 在原有帧数内补看较早话轮中尚未采样的短停顿。两段开发对话中，6 个既有出字时刻从覆盖 5 个增至 6 个。这里衡量模型能看到的内容，自动预测心声和笑声尚待独立验证。

**整桌选镜**  [画面排序](scripts/aheng_food_view.py) 在同一语义下比较最多三个整桌镜头，沿九帧检查桌面占比、横移、抖动和细节保留。两家留出门店的三组素材均选入预先圈定的可用集合，旧版也有三组命中。另一个开发案例从远景切换到更靠近菜品的俯拍。

**粉面参考选择**  [商品匹配](scripts/aheng_offer_match.py) 将酸汤粉识别为完整菜名，同时保留酸汤口味。区分实际售卖的粉面与牛排文案中用于比价的一碗粉。写手仍读取整篇原文。五项报价测试及四店口播回放通过。

**弱提示字幕**  [字幕绑定](scripts/jianying/plan_builder.py) 支持在指定的完整一句里使用单独的静态字形和轻阴影，去掉指向性放大和下单角标。逐句声音和画面特效仍按原时钟执行。隔离草稿回读时对比了 20 条轨道，只有末句字幕样式变化，29 项相关回归通过。

**同源镜头复选**  [食物选镜](scripts/aheng_food_view.py) 优先比较不同原片。候选不足三个时，加入同源且时间不重叠的合格片段，保留原有语义排序和三段上限。两店六组原片回放，符合事先标记范围的由三组增为五组，冷柜取菜一组仍优先远景。此项只测试同等优先级下的画面选择。

**开篇比较和人均**  [写手输入](scripts/aheng_writing_contract.py) 保留用户的连续口播示范。单一套餐可唯一核实分摊人数时写明人数和总价。指定首句和局部修改优先。同步区分口语中的元角、人数与食材重量。已完成四店已存输入回放和报价测试。

**整篇写作**  [正式写手输入](scripts/aheng_writing_contract.py) 只在原始请求中保留用户示范，取消额外前置的单句价格排序和重复引用，保留可核实的分摊人数。四店输入及一条口播纠正通过回放。整篇顺序实验按作者轮流留出 37 篇，首段、正文、末段分别识别 21、23、28 篇，三项同时正确 9 篇。实验考察原稿与局部换序的辨别，生产保留完整原作直达写手。

当前审阅重点是让新任务自主选对镜头、字卡、音效和落点。请分别指出首次自动决定、人工指定以及实际执行之间的差距，并给出能在未见商户素材上复验的修改建议。

## 阅读顺序

1. [任务登记](scripts/content_package_gate.py) → [制作流程](scripts/aheng_workflow.py) → [阶段约束](scripts/aheng_stage_contracts.py)。关注如何保留原任务和已确认的声音、时长及素材。
2. [材料](scripts/aheng_materials.py) → [写作](scripts/aheng_copy_authoring.py) → [编导](scripts/aheng_direction.py)。核对真人话轮与配音、原文参考、剪辑要求如何分开处理。
3. [选镜](scripts/semantic_visual_selection.py) → [区间分配](scripts/aheng_interval_binding.py) → [实际画面](scripts/aheng_visible_arrangement.py)。关注同一素材时间段的重复使用、构图与镜头连贯性。
4. [剪辑模型](scripts/aheng_editing_model.py) → [执行](scripts/aheng_execution.py) → [剪映计划](scripts/jianying/plan_builder.py)。重点审阅字幕、花字、音乐与音效的时钟和空间关系。
5. [训练构建](scripts/build_aheng_editing_training.py) 与 [模型路由](scripts/aheng_trained_editing.py) 用于核对训练和真实生产之间的差异。

## 脱敏范围

此版本保留 Python 主流程和控制结构。生成时重新格式化代码，移除注释及文档字符串，替换配置、路径、提示词、部分业务常量和正则表达式。REDACTED 表示占位。原始素材、工程、账号、权重、业务记录、第三方依赖与私有提交历史均保留在内部。此版本仅供静态代码审阅，运行和效果验证使用内部环境。

反馈请附文件路径、函数、触发条件与预期改进。
