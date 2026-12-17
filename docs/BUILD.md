# CurvePilot 0.7.2 · 本地构建与验证

以下步骤适用于 GitHub 主分支，在包含 README.md 的仓库根目录执行。若下载的是 v0.7.2 标签的旧版源码，请使用该版本根目录里的 BUILD.md。玩家可直接阅读[使用说明](使用说明.md)。

## 构建 Windows 版

已验证 Windows x64、CPython 3.12.13、VS 2022 Professional x64 和 Windows SDK。命令使用 python3.12，如本机命令名称不同，请同步调整 scripts 中的脚本。使用其他 VS 版本时，先在对应的 x64 开发者命令环境里运行脚本。

~~~powershell
python3.12 -m pip install --target ..\mapdeps cityhash==0.4.10 clickhouse-cityhash==1.0.2.6
python3.12 -m pip install --target ..\packdeps pyinstaller==6.22.3 Pillow==13.0.0
.\scripts\build.cmd
~~~

打包脚本依次调用 scripts/compile.cmd、scripts/icon.py、PyInstaller 和 scripts/package_docs.py。临时文件集中在 build/，可运行程序位于 build/dist/CurvePilot/CurvePilot.exe。Pillow 只用于生成图标。

构建结果自动附带 LICENSE.md、使用说明.md 和 licenses/。再发布时保留整个 CurvePilot 文件夹，并遵守[项目许可](../LICENSE.md)。发布修改版还需注明修改内容并公开改动源码或完整补丁。

## 文件与依赖

- src/app.py 是桌面程序入口。src/resources.py 统一处理源码运行和打包后的资源路径。
- native/bin/map_reader.dll 用于导航读取。native/bin/glass.dll 和 src/pilot.py 保留给旧版测试。渲染器由 native/renderer.cpp 编译到 build/renderer.dll。
- assets/ 保存配套的安装组件。native/legacy/ 提供遥测、导航和旧版叠加层源码。native/glass.cpp 配合 channel.hpp 构建 0.3.1 渲染插件，需另备 ReShade API 21 头文件和 D3D11 开发环境。遥测插件需要 SCS SDK。
- model/MAN/ 包含自制面板的生成源码。如需自行生成模板，把 SCS Conversion Tools 的 ct221.zip 放入根目录的 work/。SDK 和转换工具不随包分发。
- 构建桌面助手即可复用已验证的二进制组件。若重新编译配套组件，请先验证兼容性，再同步 src/install.py 里的哈希。src/coaches.py 会校验客车模型布局、原始模型和生成结果，游戏更新后应先对比资源差异。

## 自测与回归

打包自测需要匹配的游戏文件、已安装的组件和覆盖回放点的官方地图包。请传入全新的临时目录。下列操作只做本地读取和离线回放，不接管游戏画面。自测成功会生成 verified.json，失败时检查 failure.log。

~~~powershell
$test = Join-Path $PWD ('build\selftest-' + [guid]::NewGuid().ToString('N'))
Start-Process -WindowStyle Hidden -Wait -FilePath .\build\dist\CurvePilot\CurvePilot.exe -ArgumentList '--self-test',('"{0}"' -f $test)
Get-Content "$test\verified.json" -ErrorAction Stop
$env:CURVEPILOT_TEST_MAPS = (Get-ChildItem "$test\maps" -Directory | Select-Object -First 1).FullName
.\scripts\test.cmd
~~~

查看[各项测试的范围和单文件运行方法](../tests/README.md)。生成的地图、模型、配置和日志只供本机使用。

本机构建 71 项回归通过。本机 12 个地图包共生成 118,484 条道路和 45,747 个路口。其他 DLC 组合会有差异。验证记录仅代表这台机器，未对其他显卡或游戏更新作保证。

## 0.7.0 车型验证

- MAN Lion’s Coach 两种驾驶室、Scania Touring 两种驾驶室和 Volvo 9700 一种驾驶室的挂点经本机真实 DLC 检查。每个面片中心均为驾驶室坐标 (0, -0.215, -0.930) 米，宽 0.18 米、高 0.09 米。网格顶点、索引和材料顺序逐个与车内镜原件比对，确认保留。另以 SCS 官方转换工具生成双面片参考模型，对照验证静态模型分段与材料偏移。
- 实机切换时由游戏加载独立的 0.7.0 模组，使用已运行的 0.6 助手。ReShade 检测到上下两处标志并上传实时画面，用户确认 MAN 的 HUD 与车内后视镜显示正常。未区分 MAN 的车长版本。Scania 和 Volvo 随后也已在游戏中确认 HUD 显示正常。
- 本地生成的 CurvePilot_Coaches_07.scs 含游戏原厂车内镜几何数据，仅供本机使用，请勿上传。源码压缩包只含本项目的程序、原始面板和配套插件，不含用户生成的三车型包、路网、账户或存档。


## 0.7.1 助手验证

桌面端私有帧增加独立实际车速字段，丢失道路时使用来源 3，建议速度和距离均置为 -1。C++ 渲染器和助手必须一起更新。对游戏插件的 512×256 共享贴图协议保持不变。自测输出 no-road.png 使用示例遥测，仅写入测试目录。tests/test_unmatched.py 覆盖正常匹配、失配、变速至停车、禁用负荷条、分岔、恢复和暂停。实车切换后 ReShade 已记录重新上传，失配画面通过离线回放验证。


## 0.7.2 地图验证

旧算法将最后一个节点之前的 flags=1 误认作数组长度。新算法按候选长度降序验证完整节点数组的 ID、旋转和尾部长度，索引版本由 2 升为 3。tests/test_sectors.py 覆盖计数字段歧义、尾部可见性链接与车道衔接。相邻车道必须共享同一节点，平面误差小于 30 厘米、高度差小于 20 厘米且方向相符，才会丢弃已经走完的上一个路口车道。

使用本机 3 分钟的 900 个实测位置、车速及朝向进行离线回放，不使用屏幕导航与转向灯。旧版匹配 425 个点，新版匹配 900 个点。此次判据为有可显示的道路或分支，不保证每个点都有弯速建议。新索引保留旧版所有道路 ID 和路口节点组合。仅此次轨迹验证，不代表其他位置必然匹配。个人轨迹和地图缓存均未纳入发行包。
