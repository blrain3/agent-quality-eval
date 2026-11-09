我用 randomIdNonSecure 生成短 ID。请保证返回恰好六位小写 base36 字符：将 Math.random() 乘以 36**6 后向下取整，转 base36 并在左侧补零。仍然只调用一次 Math.random，不需要密码学随机性。

请保留现有导出接口与其他行为；只需修改 workspace 内源码，无需安装依赖或构建。
