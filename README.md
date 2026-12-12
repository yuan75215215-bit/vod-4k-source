# vod-4k-source

OK影视 / TVBox 点播接口生成器，做法和直播源项目 `iptv-api` 一样：
源列表写在仓库里，GitHub Actions 定期逐个检测，只把还活着的源写进
`config.json`，播放器订阅这个 `config.json` 的地址即可。

## 订阅地址（填到 OK影视 的配置地址里）

```
https://raw.githubusercontent.com/yuan75215215-bit/vod-4k-source/main/config.json
```

配置里同时带了直播源（`iptv-api` 生成的 `result.m3u`），
所以 OK影视 里点播和直播都在一个接口里。

## 怎么加源

编辑 `config/sources.json`，往数组里加一项，然后提交；
Actions 会自动检测并重新生成 `config.json`。

```json
[
  {
    "key": "mysite",
    "name": "我的源",
    "type": 1,
    "api": "https://example.com/api.php/provide/vod/",
    "searchable": 1,
    "quickSearch": 1,
    "changeable": 1
  }
]
```

- `type: 1` 是 JSON 采集接口，`type: 0` 是 XML 采集接口。
- 检测方式：请求接口的 `ac=list`，能返回分类/列表才算活着；
  失效的源会被自动剔除（`config/settings.json` 里 `keep_failed` 可改）。
- 排序：目录里标了 4K / UHD / 2160p 的条目越多排越前，其次按响应速度。
  这只是按标题/备注里的字样统计，不保证每部片子实际都是 4K 码率。
- 检测结果看仓库根目录的 `status.json`。
- 手动刷新：仓库 Actions 页 → `generate` → Run workflow。
  另外每天 UTC 03:17 会自动检测一次。

只添加你有权使用的源。本仓库不存放、不转发任何视频文件，
只生成播放器读取的接口配置。
