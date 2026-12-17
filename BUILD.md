# CurvePilot 0.7.2 · 本地构建与验证

Windows x64，CPython 3.12.13，VS 2022 Professional x64，Windows SDK。在包含 app.py 的项目根目录操作。下方使用 PowerShell。使用可在命令行执行的 python3.12，若没有这个别名，请将构建脚本里的 python3.12 换成对应的 Python 3.12 解释器。

1. 安装开发依赖。可以使用独立虚拟环境或按脚本约定使用上一级下的两个依赖目录。
2. 运行 compile.cmd 编译 HUD 渲染器与只读测试工具。如使用不同版本的 VS，请调整 vcvars64.bat 路径。
3. 运行 build.cmd。结果在上一级 dist072\CurvePilot。分发时包含整个文件夹，附上使用说明与许可证，勿带个人数据。图标生成使用的 Pillow 仅为构建依赖。

~~~powershell
python3.12 -m pip install --target ..\mapdeps cityhash==0.4.10 clickhouse-cityhash==1.0.2.6
python3.12 -m pip install --target ..\packdeps pyinstaller==6.22.3 Pillow==13.0.0
.\compile.cmd
.\build.cmd
~~~

assets 是配套的已验证版本。map_reader.dll 供导航读取，glass.dll 和 pilot.py 仅供旧版测试。native\legacy 提供对应遥测、导航和旧版叠加层源码。native\glass.cpp 配合 channel.hpp 为 0.3.1 渲染插件，需要另备 ReShade API 21 头文件及 D3D11 开发环境。遥测源码需要 SCS SDK。model\MAN 是 0.3.2 自制面板的构建源码，另需在项目根目录下的 work 放置 SCS Conversion Tools ct221.zip。上述 SDK 和工具不随包分发，构建桌面助手可直接沿用现有组件；重新编译组件后须先验证兼容性再同步 install.py 的组件哈希。coaches.py 读取原厂静态内后视镜和五种驾驶室的挂点，验证原模型哈希与 PMG/PMD 布局，追加独立的显示面片并重算边界和偏移。安装器使用整个生成包的 SHA-256 作为最后一道校验。游戏更新后请先对比新版资源，不要直接去掉检查。

## 回归

自测要求本机具有匹配的游戏文件、已安装的完整组件及覆盖回放点的官方地图包。传入全新的临时目录。自测只做本地读取与离线回放，窗口隐藏，不接管实时通道。完成后检查 verified.json 或 failure.log。用下列指令运行旧回放与新增的安装、渲染、配置测试。

~~~powershell
$test = Join-Path $PWD 'testdata'
Start-Process -WindowStyle Hidden -Wait -FilePath ..\dist072\CurvePilot\CurvePilot.exe -ArgumentList '--self-test','testdata'
Get-Content "$test\verified.json"
$env:PYTHONPATH="$(Resolve-Path ..\mapdeps);$(Resolve-Path ..\packdeps)"
$env:CURVEPILOT_TEST_MAPS=(Get-ChildItem "$test\maps" -Directory | Select-Object -First 1).FullName
python3.12 -B -X utf8 -m unittest discover
~~~

本机构建 71 项回归通过。本机 12 个地图包共生成 118,484 条道路和 45,747 个路口。其他 DLC 组合会有差异。验证记录仅代表这台机器，未对其他显卡或游戏更新作保证。

## 0.7.0 车型验证

- MAN Lion’s Coach 两种驾驶室、Scania Touring 两种驾驶室和 Volvo 9700 一种驾驶室的挂点经本机真实 DLC 检查。每个面片中心均为驾驶室坐标 (0, -0.215, -0.930) 米，宽 0.18 米、高 0.09 米。网格顶点、索引和材料顺序逐个与车内镜原件比对，确认保留。另以 SCS 官方转换工具生成双面片参考模型，对照验证静态模型分段与材料偏移。
- 实机切换时由游戏加载独立的 0.7.0 模组，使用已运行的 0.6 助手。ReShade 检测到上下两处标志并上传实时画面，用户确认 MAN 的 HUD 与车内后视镜显示正常。未区分 MAN 的车长版本。Scania 和 Volvo 随后也已在游戏中确认 HUD 显示正常。
- 本地生成的 CurvePilot_Coaches_07.scs 含游戏原厂车内镜几何数据，仅供本机使用，请勿上传。源码压缩包只含本项目的程序、原始面板和配套插件，不含用户生成的三车型包、路网、账户或存档。


## 0.7.1 助手验证

桌面端私有帧增加独立实际车速字段，丢失道路时使用来源 3，建议速度和距离均置为 -1。C++ 渲染器和助手必须一起更新。对游戏插件的 512×256 共享贴图协议保持不变。自测输出 no-road.png 使用示例遥测，仅写入测试目录。test_unmatched.py 覆盖正常匹配、失配、变速至停车、禁用负荷条、分岔、恢复和暂停。实车切换后 ReShade 已记录重新上传，失配画面通过离线回放验证。


## 0.7.2 地图验证

旧算法将最后一个节点之前的 flags=1 误认作数组长度。新算法按候选长度降序验证完整节点数组的 ID、旋转和尾部长度，索引版本由 2 升为 3。test_sectors.py 覆盖计数字段歧义、尾部可见性链接与车道衔接。相邻车道必须共享同一节点，平面误差小于 30 厘米、高度差小于 20 厘米且方向相符，才会丢弃已经走完的上一个路口车道。

使用本机 3 分钟的 900 个实测位置、车速及朝向进行离线回放，不使用屏幕导航与转向灯。旧版匹配 425 个点，新版匹配 900 个点。此次判据为有可显示的道路或分支，不保证每个点都有弯速建议。新索引保留旧版所有道路 ID 和路口节点组合。仅此次轨迹验证，不代表其他位置必然匹配。个人轨迹和地图缓存均未纳入发行包。
