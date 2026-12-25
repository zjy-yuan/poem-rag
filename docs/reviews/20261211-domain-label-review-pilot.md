# 领域标签独立人工盲标审阅稿

> 采样清单：`domain-label-review-pilot-v1-sampling`
> 清单 SHA-256：`cc9d49f052abd49a7bbf4a6ebdb894779e05e544de9c011910a81eeb8a758fc4`
> 清单生成时间：`2026-12-11T04:27:14.310897+00:00`
> 标注文件：`data/eval/domain_label_review_pilot_v1_annotation.json`

只依据每首作品正文中的直接证据填写标签；作品常识、作者生平、模型记忆和
检索预测都不能替代正文证据。空行计入行号，`line_start` 与 `line_end`
均为包含关系。没有受控标签时保留空列表。

可按作品编号反馈标签与证据行号，例如 `1. imagery=月（L2）`。空标签结论写
`无`，存疑可补一句理由。请先完成这份正文盲标，再打开模型候选。若记录人工成本，
请为每首作品记下实际阅读和判断所用的秒数。

## 受控标签

- `imagery`：夕阳、月、杨柳、流水、落花、鸿雁
- `emotion`：伤春、孤独、思乡、旷达、离别
- `theme`：中秋、山水田园、登临、羁旅、边塞
- `allusion`：庄周梦蝶、霸王别姬

## 1. 早春呈水部张十八员外 / 初春小雨

- 作者：韩愈
- 朝代：唐
- 分层：`tang-poem`
- `external_id`：`5b9a1433367d5cab18668619`
- 正文 SHA-256：`dea23801397ad9d6bf160430c75ccaa1f01a8b028e35bb2e01fedf28023ca518`
- 来源：aopao/chinese-gushiwen
- 来源 URL：https://raw.githubusercontent.com/aopao/chinese-gushiwen/c2345d0abf2404b8b3601e4afc2e8fd12f90d6c8/guwen/guwen0-1000.json

### 行号正文

~~~text
1 | 天街小雨润如酥，草色遥看近却无。
2 | 最是一年春好处，绝胜烟柳满皇都。
~~~

### 人工标注位

- imagery：杨柳（L2）
- emotion：无
- theme：无
- allusion：无
- review_note：L2“烟柳”直接对应杨柳意象。虽然正文描写春景，但没有明确的伤春情绪。

## 2. 锦瑟

- 作者：李商隐
- 朝代：唐
- 分层：`tang-poem`
- `external_id`：`5b9a120b367d5c5b84062a94`
- 正文 SHA-256：`a8ad89a59d299cf6164b93a15ebe1d99fe95682072d6f84d8a2cd3052ef19d7a`
- 来源：aopao/chinese-gushiwen
- 来源 URL：https://raw.githubusercontent.com/aopao/chinese-gushiwen/c2345d0abf2404b8b3601e4afc2e8fd12f90d6c8/guwen/guwen0-1000.json

### 行号正文

~~~text
1 | 锦瑟无端五十弦，一弦一柱思华年。
2 | 庄生晓梦迷蝴蝶，望帝春心托杜鹃。
3 | 沧海月明珠有泪，蓝田日暖玉生烟。
4 | 此情可待成追忆，只是当时已惘然。
~~~

### 人工标注位

- imagery：月（L3）
- emotion：无
- theme：无
- allusion：庄周梦蝶（L2）
- review_note：L2“庄生晓梦迷蝴蝶”直接对应庄周梦蝶典故。L3“沧海月明”对应月意象。“惘然”表达惆怅，但不直接对应现有受控情绪标签。

## 3. 除夜雪

- 作者：陆游
- 朝代：宋
- 分层：`song-work`
- `external_id`：`5b9a143f367d5cab18668664`
- 正文 SHA-256：`3355d581c5eea1ce48524a9137472625b3f8857678acfb90e5faf6087602e36c`
- 来源：aopao/chinese-gushiwen
- 来源 URL：https://raw.githubusercontent.com/aopao/chinese-gushiwen/c2345d0abf2404b8b3601e4afc2e8fd12f90d6c8/guwen/guwen0-1000.json

### 行号正文

~~~text
1 | 北风吹雪四更初，嘉瑞天教及岁除。
2 | 半盏屠苏犹未举，灯前小草写桃符。
~~~

### 人工标注位

- imagery：无
- emotion：无
- theme：无
- allusion：无
- review_note：正文出现北风、雪、灯等意象，但均不在受控意象列表中。“岁除”不等于中秋，不能标注中秋主题。

## 4. 端午三首

- 作者：赵蕃
- 朝代：宋
- 分层：`song-work`
- `external_id`：`5b9a1470367d5cab186687ab`
- 正文 SHA-256：`341523733db2af4fee18a8f0c2b059dd11b8134317f395b43d96ef6d612a8cd5`
- 来源：aopao/chinese-gushiwen
- 来源 URL：https://raw.githubusercontent.com/aopao/chinese-gushiwen/c2345d0abf2404b8b3601e4afc2e8fd12f90d6c8/guwen/guwen0-1000.json

### 行号正文

~~~text
1 | 谩说投诗赠汨罗，身今且乐奈渠何。
2 | 尝闻求福木居士，试向艾人成祝呵。
3 |
4 | 忠言不用竟沉死，留得文章星斗罗。
5 | 何意更觞昌歜酒，为君击节一长歌。
6 |
7 | 年年端午风兼雨，似为屈原陈昔冤。
8 | 我欲于谁论许事，舍南舍北鹁鸠喧。
~~~

### 人工标注位

- imagery：无
- emotion：孤独（L8）
- theme：无
- allusion：无
- review_note：L8“我欲于谁论许事”体现无人可以倾诉、交流的孤独感。正文虽然提及汨罗、屈原，但不属于给定的两项受控典故。端午也不属于给定主题标签。

## 5. 忆江南 其二 忆姑叔

- 作者：金启孮
- 朝代：近代
- 分层：`other-dynasty`
- `external_id`：`5b9a18c6367d5c0f40d2308a`
- 正文 SHA-256：`3c6b0207f0f5c06d62dc8c4794c127f8c6b6798065a7879335c374847ba293ef`
- 来源：aopao/chinese-gushiwen
- 来源 URL：https://raw.githubusercontent.com/aopao/chinese-gushiwen/c2345d0abf2404b8b3601e4afc2e8fd12f90d6c8/guwen/guwen2001-3000.json

### 行号正文

~~~text
1 | 江南忆，路遥信难传。吴越山峦迷战雾，秣陵城畔起烽烟。
2 |
3 | 牵挂自年年。
~~~

### 人工标注位

- imagery：无
- emotion：思乡（L1、L3）
- theme：无
- allusion：无
- review_note：L1“江南忆，路遥信难传”与L3“牵挂自年年”共同体现对远方江南的持续思念，归入思乡。没有足够证据将其进一步归为羁旅。

## 6. 点绛唇三月晦日于常熟虞山赋此送春

- 作者：张力夫
- 朝代：当代
- 分层：`other-dynasty`
- `external_id`：`5b9a18af367d5c0f40d22ff2`
- 正文 SHA-256：`595738b3f7b14abb6fa11d428120c297ca92f8809f7a12968d53ba0d4ca90e60`
- 来源：aopao/chinese-gushiwen
- 来源 URL：https://raw.githubusercontent.com/aopao/chinese-gushiwen/c2345d0abf2404b8b3601e4afc2e8fd12f90d6c8/guwen/guwen2001-3000.json

### 行号正文

~~~text
1 | 石上淙淙，晚来泉壑飞花少。碧峰盘绕，松竹知归鸟。
2 |
3 | 闲话维摩，闲对茶烟袅。春悄悄，梦痕鸿爪，一并消磨了。
~~~

### 人工标注位

- imagery：流水（L1）、落花（L1）
- emotion：伤春（L1、L3）
- theme：山水田园（L1）
- allusion：无
- review_note：L1“石上淙淙”“泉壑”体现山泉流水；“飞花少”按花瓣飘落理解，归入落花。L1与L3的“飞花少”“春悄悄”共同表现春景消退及惜春情绪。L3“鸿爪”不等于鸿雁意象；“维摩”不属于给定典故。

## 7. 相思令·吴山青

- 作者：林逋
- 朝代：宋
- 分层：`long-text-or-ci`
- `external_id`：`5b9a17d8367d5c0f40d22a53`
- 正文 SHA-256：`7f475edd6fbbd7b109f961dbf2cd8836ac3df8f4a6a4a97d0f0ea1e39958c501`
- 来源：aopao/chinese-gushiwen
- 来源 URL：https://raw.githubusercontent.com/aopao/chinese-gushiwen/c2345d0abf2404b8b3601e4afc2e8fd12f90d6c8/guwen/guwen1001-2000.json

### 行号正文

~~~text
1 | 吴山青，越山青，两岸青山相送迎，争忍有离情？
2 | 君泪盈，妾泪盈，罗带同心结未成，江边潮已平。
~~~

### 人工标注位

- imagery：流水（L2）
- emotion：离别（L1、L2）
- theme：无
- allusion：无
- review_note：L1“相送迎，争忍有离情”直接表达离别。L2“江边潮已平”将江潮作为流水类水流意象。青山虽属于自然景物，但作品没有明确的山水田园主题。

## 8. 满江红·小住京华

- 作者：秋瑾
- 朝代：清
- 分层：`long-text-or-ci`
- `external_id`：`5b9a1448367d5cab186686a0`
- 正文 SHA-256：`bdb231ce94e80f4ee5475355c3caf551ec5cafc06c0cda7d79b955b241edfe3f`
- 来源：aopao/chinese-gushiwen
- 来源 URL：https://raw.githubusercontent.com/aopao/chinese-gushiwen/c2345d0abf2404b8b3601e4afc2e8fd12f90d6c8/guwen/guwen0-1000.json

### 行号正文

~~~text
1 | 小住京华，早又是，中秋佳节。为篱下，黄花开遍，秋容如拭。四面歌残终破楚，八年风味徒思浙。苦将侬，强派作蛾眉，殊未屑！(徒思浙 一作：独思浙，蛾眉 一作：娥眉)
2 |
3 | 身不得，男儿列。心却比，男儿烈！算平生肝胆，因人常热。俗子胸襟谁识我？英雄末路当磨折。莽红尘，何处觅知音？青衫湿！(俗子 一作：俗夫，磨折 一作：折磨)
~~~

### 人工标注位

- imagery：无
- emotion：思乡（L1）、孤独（L3）
- theme：中秋（L1）
- allusion：无
- review_note：- L1“中秋佳节”直接对应中秋主题；“徒思浙”体现思乡。L3“何处觅知音？青衫湿”体现孤独。L1“四面歌残终破楚”可以联系到四面楚歌典故，但给定受控标签是霸王别姬，二者不能直接等同，因此不标。
