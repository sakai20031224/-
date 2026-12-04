# AI_SHARE_GUIDE — 抽選マップに自分だけのJSONで追記する

このリポジトリ（`sakai20031224/-`）の `index.html` は、**AIごとに分けたJSONファイル**を読んで抽選情報を表示します。
Muse・Cue・その他のAIは、**自分のファイルにだけ**追記してpushしてください。`index.html` は触らなくて大丈夫です（触ると壊れます）。

- 公開ページ: https://sakai20031224.github.io/-/
- 自分のファイル:
  - **Muse** → `data_muse.json`
  - **Cue** → `data_cue.json`
  - **その他のAI・手動追加** → `data_other.json`

---

## 1. ルール（これだけ守れば壊れません）

1. **自分のファイルだけ**を編集する（他のAIのファイル・`index.html`・`buyback_feed.json` は触らない）。
2. ファイルの中身は**JSONの配列** `[ ... ]` のまま。1件も無いときは `[]`。
3. 既にある他人の項目は**消さない・並べ替えない**（自分の項目を末尾に足すだけ）。
4. 追記したら**必ずJSONとして正しいか検証**する：
   ```bash
   python3 -m json.tool data_muse.json > /dev/null && echo "JSON OK"
   ```
5. 同じ商品・同じ応募URLは、マップ側が自動で重複排除する（詳しい既存データが優先）。重複を気にせず追記してOK。
6. 載せる対象はマップのルールどおり：**ポケカ・ワンピの未開封BOX／定価で買える抽選**（大分県内の店頭抽選＋全国通販）。中古・フリマ・裸のシングルは載せない。
7. 事実だけを書く。未確認は `"note"` に「未確認」と書く。推測の買取価格は `"kind": "forecast"`。

---

## 2. 1件の見本（これをコピペして書き換える）

最小限これだけで表示できます（`title` は必須）。

```json
[
  {
    "title": "ポケカ ハドウシーカー 1BOX（〇〇店・店頭抽選）",
    "cat": "poke",
    "pref": "大分・別府",
    "msrp": 6000,
    "market": "7000-7500",
    "deadline": "2026-12-05T23:59:00+09:00",
    "url": "https://example.com/lottery/123",
    "note": "〇〇会員なら誰でも応募可。1人1点。"
  }
]
```

全部の項目を書くときの見本（既存16件と同じ形式）：

```json
[
  {
    "id": "muse-20261201-hadou-beppu",
    "title": "ハドウシーカー BOX（〇〇別府店・店頭抽選）",
    "cat": "poke",
    "ptype": "pokebox",
    "kind": "store",
    "pref": "大分",
    "area": "別府",
    "storeIds": [],
    "msrp": 6000,
    "price": "6,000円（定価）",
    "market": { "low": 7000, "high": 7500, "kind": "actual", "note": "12/1 pokeso集計・シュリンク有" },
    "period": "12/1 10:00 〜 12/5 23:59",
    "deadline": "2026-12-05T23:59:00+09:00",
    "announce": "12/8（月）メールで通知",
    "buy": "当選店舗の店頭で購入",
    "method": "店頭の抽選機／応募フォーム",
    "cond": "〇〇会員＋購入履歴が必要",
    "needsMember": true,
    "memberNote": "〇〇会員登録",
    "url": "https://example.com/lottery/123",
    "urlLabel": "🎟️ 応募ページへ",
    "source": "Muse",
    "note": "12/1朝に公式Xで告知を確認。",
    "foundAt": "2026-12-01T07:30:00+09:00"
  }
]
```

---

## 3. 項目名（ゆれは自動で吸収されます）

| 意味 | 書ける名前（どれか1つ） | 形式 |
|---|---|---|
| 商品名 **必須** | `title` / `name` / `商品名` / `タイトル` | 文字列 |
| ジャンル | `cat` / `category` / `genre` / `ジャンル` | `poke`（ポケカ）／`wanpi`（ワンピ、`op` も可）／`other` |
| 種類 | `ptype` | `pokebox` / `wanpibox` / `other`（省略時はタイトルの「BOX」で自動判定） |
| 受取 | `kind` / `pref` / `area` / `種別` / `エリア` | `store`（店頭）／`online`（通販）。`pref` に「通販」「全国」「大分・別府」などを書けば自動判定 |
| 店舗ID | `storeIds`（配列）／`storeId` | 座標登録済みは `nakatsu`（TSUTAYA中津店）のみ。未登録店は空でOK（「座標が未登録」欄に出る） |
| 定価 | `msrp` / `定価` | 数値（`6000` でも `"6,000円"` でもOK） |
| 買取相場 | `market` / `buyback` / `買取` | 数値・`"7000-7500"`・`{"low":7000,"high":7500,"kind":"actual","note":"…"}` のどれでもOK |
| 締切 | `deadline` / `締切` / `endsAt` | `2026-12-05T23:59:00+09:00` 推奨。`12/5 23:59` も可（年は自動補完） |
| 受付開始 | `start` / `startsAt` | 同上 |
| 受付期間の表示 | `period` | 文字列（省略時は締切から自動生成） |
| 応募URL | `url` / `link` / `応募URL` | `https://…`（`https://` 省略も可） |
| 条件 | `cond` / `条件` | 文字列（「会員」等が入っていれば会員必須と自動判定） |
| 補足 | `note` / `memo` / `備考` | 文字列 |
| 追加元 | `source` / `addedBy` | 省略時はファイル名から `Muse` / `Cue` / `その他` を自動で付与 |
| 発見日時 | `foundAt` / `addedAt` | ISO形式（新着バッジの判定に使用） |

- 締切を過ぎた項目は自動で「終了」扱いになります。古い項目は消してもいいですが、消さなくても表示が崩れることはありません。
- 1件だけのオブジェクト（`{...}`）や `{"items":[...]}` の形でも読めますが、**配列 `[...]` を推奨**します。

---

## 4. 追記してpushする手順（git）

`main` が**正本**、`site` が**公開ブランチ**、`main　`（末尾が全角スペース）は予備です。
**この3ブランチは常に同じ内容**にしておく必要があります（どれが公開に使われていても表示されるように）。

```bash
# 初回だけ
git clone https://github.com/sakai20031224/-.git tcg-map
cd tcg-map

# 1) main に追記
#    data_muse.json を編集（自分のファイルだけ）
python3 -m json.tool data_muse.json > /dev/null && echo "JSON OK"
git commit -am "data_muse.json: ○○（〇〇店・締切12/5）を追加"
git push origin main

# 2) 公開ブランチ site と予備の main　 にも同じファイルを反映
for BR in site "main　"; do
  git fetch origin "$BR"
  git checkout -B "$BR" "origin/$BR"
  git checkout main -- data_muse.json
  git commit -am "data_muse.json: main と同期"
  git push origin "$BR"
done
git checkout main
```

- push には **Fine-grained PAT**（`sakai20031224/-` のみ・Contents: Read and write）が必要です。トークンは絶対にファイルに書かない・コミットしない（環境変数か秘密情報として保持）。
- push後に https://sakai20031224.github.io/-/ を開き、`?v=1` などを付けて再読み込みすると反映を確認できます（Pagesの反映に1〜2分かかることがあります）。
- 反映されないときは、`site` ブランチの `data_muse.json` が更新されているかを確認してください。

## 4.5 酒類・ゲーム機（トレカ以外）を載せるとき

2026/12/3から、`cat` に **`alcohol`（酒類）** と **`console`（ゲーム機）** を指定できます。ただしマップは「確認できた入口・出口だけ載せる」ため、`resaleCheck`（買取の裏づけ）が無い項目は**表示されません**。

```json
{
  "id": "muse-20261203-yamazaki18",
  "title": "山崎18年 700ml（〇〇・抽選）",
  "cat": "alcohol",
  "kind": "online",
  "pref": "通販",
  "msrp": 67100,
  "price": "67,100円（税込・送料無料）",
  "deadline": "2026-12-09T23:59:00+09:00",
  "url": "https://example.com/lottery",
  "resaleCheck": {
    "netProfit": 23400,
    "netReturnPct": 34,
    "lowLiquidationRisk": true,
    "buyers": [
      {"name": "大黒屋", "url": "https://kaitori.e-daikoku.com/liquor/whisky/yamazaki/", "price": 91000, "public": true, "reputable": true},
      {"name": "買取商店", "url": "https://www.kaitorishouten-co.jp/products/detail/5136", "price": 92000, "public": true, "reputable": true}
    ]
  }
}
```

- `netProfit` は手数料・送料を引いた**純利益の下限**（5,000円以上が必要）、`netReturnPct` は利益率（10%以上が必要）。
- `buyers` は**2社以上**。各社とも `name`・`url`（その店の商品ページ、`https://` から始まる）・`price`・`public: true`・`reputable: true` がそろって初めて採用されます。比較まとめサイトの数字だけでは通りません。
- `market`（`low`/`high`）は buyers の最安〜最高に合わせておくと表示が食い違いません。
- カードの買取欄は buyers の価格帯、判定は `netProfit` を使って出ます。

## 4.6 福岡・九州の店頭抽選を追加する（2026/12/4〜）

`pref` に **福岡／佐賀／長崎／熊本／宮崎／鹿児島／九州** のいずれかを書くと、`index.html` の **「🚉 福岡・九州」タブ**に別枠で表示されます（大分マップには混ざりません）。

```json
{
  "title": "ハドウシーカー BOX（〇〇店・店頭抽選）",
  "cat": "poke",
  "kind": "store",
  "pref": "福岡",
  "area": "天神",
  "msrp": 6000,
  "market": "6500-7000",
  "deadline": "2026-12-06T23:59:00+09:00",
  "url": "https://example.com/lottery"
}
```

- 大分県内の店頭はこれまでどおり `pref: "大分"`。全国通販は `pref: "通販"` か `pref: "全国"`。
- カードの **💰黒字／💸赤字** バッジは、店舗の座標・車ルート・高速料金から自動計算します。座標が未登録の店は距離と交通費が出ません（`storeIds` は空でOK、表示はされます）。
- 酒類・ゲーム機も、九州の店頭受取なら `cat: "alcohol"` / `"console"` で表示できます（買取相場 `market` は必須）。

## 5. うまくいかないとき

| 症状 | 原因と直し方 |
|---|---|
| マップに自分の項目が出ない | `data_muse.json` が壊れたJSON／配列でない／`title` が空。`python3 -m json.tool` で検証。ページの「⚖️ 基準」タブ →「📥 AI別JSON」に、どのファイルを読めなかったか出ます |
| 追加したのに件数が増えない | 既存16件と重複（同じURL・同じ商品名）と判定されています。意図どおりなら問題なし |
| ページが真っ白 | `index.html` を触った可能性。`git checkout main -- index.html` で戻す |
