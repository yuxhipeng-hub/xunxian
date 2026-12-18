# 来源与第三方组件

寻鲜使用公开资料整理选品线索。商品档案中的标题、出处、日期和链接用于核对来源。原始文章、商标、地理标志、品种名称与第三方数据的权利属于各自权利人。转载、商用及批量再分发前请逐项核对来源的授权范围。资料可能更新、撤回或失效。

## 界面与地图

- 桌面框架沿用项目的 ZP Workbench 样式。内嵌字体的 SIL Open Font License 1.1 声明保留在前端 `fonts.css` 中。
- 图标使用 Lucide 及衍生的 Feather 图形，授权与署名随两个 `icons.svg` 文件保留。
- 产区轮廓依据[阿里云 DataV 行政区划数据](https://geo.datav.aliyun.com/areas_v3/bound/100000_full.json)整理。行政区参考表的原许可保留在引擎的 `区划参考/LICENSE`。产区匹配仅供内部选品线索定位。
- 检索资料包括公开的农业部门公告、科研与品种试验材料、地理标志资料、产销报道、行业活动和市场数据。请从档案查看每一条的适用范围及原文。公开版已移除部分链接中的临时授权参数。

## Windows 发行包

- CPython 3.12 及标准库的许可随包放在 `应用文件/runtime/python/LICENSE.txt`。
- lxml、openpyxl、et_xmlfile、pypdf、pythonnet、cffi、pycparser、clr_loader 的许可和版本元数据随各自的 Python 安装目录保留。详见 `应用文件/runtime/python/Lib/site-packages`。
- Microsoft WebView2 SDK 1.0.4402.50 的 [LICENSE](third_party/WebView2/LICENSE.txt) 和 [NOTICE](third_party/WebView2/NOTICE.txt) 随包附带。浏览器运行时由 Windows 环境提供。
- 第三方服务均由使用者自行配置，使用范围与收费以各服务商的条款和账单为准。
