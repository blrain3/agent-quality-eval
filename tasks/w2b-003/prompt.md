我用 googleFontSubsetHref 请求标题字体子集。URL 的 text 参数应先按 Unicode 码点去重、保持首次出现顺序，然后 encodeURIComponent；不能按 UTF-16 半个代理项处理 emoji。字体仍优先用 title，否则回退 header，保留现有字体轴格式。不要改变 googleFontHref 的行为。

请保留现有导出接口与其他行为；只需修改 workspace 内源码，无需安装依赖或构建。
