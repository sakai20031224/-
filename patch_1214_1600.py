# -*- coding: utf-8 -*-
"""12/14 16:00回: 相場を12/14 16:00値へ更新し、イオンスタイルオンラインの30th再販抽選を追加。"""
import json, re, copy

M30 = ("12/14 16:00 pokeso（シュリンク付き・31店）：最高18,800円（トレカショップKURO）／"
       "買取北斎・シンソク18,600円／トレカマサイ・コレクターズ・ギルド・トレカラウンジ・買取当番・ホムラ・"
       "トレカZ・エノキング・TOP OFFER 18,500円／中央値18,000円、価格帯13,000〜18,800円"
       "（12/14 08:00の20,000から−1,200。30日前22,500円→−16.4%）。"
       "シュリンクなしは最高16,300〜16,500円（トレカショップKURO・買取マッチョ16,300円／集約ページ表記の高値屋16,500円）"
       "／ペリペリなしは最高13,000〜14,000円。")
MBOLT = ("12/14 16:00 pokeso（シュリンク付き・24店）：最高20,500円（買取ミナト）／携帯空間20,200円／"
         "買取ミライ20,000円／買取北斎19,500円ほか／中央値19,300円"
         "（12/14 08:00の21,500から−1,000。30日前23,000円→−10.9%）。シュリンクなしは最高18,000円（買取北斎）。")
M151 = ("12/14 16:00 pokeso（シュリンク付き・28店）：最高42,000円（トレカマサイ・TOP OFFER・携帯空間・ラントゥ）／"
        "森森買取41,800円／モバイル一番40,500円／中央値38,600円"
        "（12/14 08:00の45,000から−3,000。30日前は45,000前後）。シュリンクなしは最高39,000円（トレカマサイ）。")
MVSTAR = ("12/14 16:00 pokeso（シュリンク付き・24店）：最高25,900円（トレカマサイ・据え置き）／"
          "トレカショップKURO 25,300円／携帯空間・ラントゥ・シンソク・モバイル一番25,000円／中央値24,500円。"
          "RUVO（12/13・12店）でも25,900円で裏取り。")
MTERA = ("12/14 16:00 pokeso（シュリンク付き・30店）：最高16,000円（買取コレクターズ・トレカバンク・トレカラウンジ）／"
         "中央値14,850円（12/14 08:00の17,200から−1,200）。シュリンクなしは最高14,200円（買取EXPO）。")
MINF = ("12/14 16:00 pokeso（シュリンク付き・30店）：最高15,000円（トレカマサイ・トレカバンク・買取ミナト）／"
        "中央値14,150円（12/14 08:00の15,800から−800）。シュリンクなしは最高13,300円（トレカマサイ）。")
MPS5 = ("12/14 16:00時点（pokeso PS5 17機種・買取レーダー12/14 15:58・買取ルデヤ12/14 16:11・新品未開封）："
        "CFI-7100B01 最高251,000円（買取ルデヤ・ドラゴンモバイル251,000／ハチ買取250,900／一丁目・海峡通信250,700／"
        "PANDA 250,200／ホムラ・ギルド250,100／森森250,000）。12/14 08:00の250,200から+800。"
        "入口（定価・抽選）は12/13 23:59のノジマ福袋で終了し、いまは受付中の抽選0件・先着の再入荷待ち（12/14 X検索でも新規告知0件）。")
MSW = ("12/14 16:00 pokeso（新品未開封・28店）：最高82,000円（買取ポケット・ドラゴンモバイル）／"
       "TOP OFFER 81,800円／エノキング・ルデヤ・JCKA・TOJO・SY 81,500円／中央値81,000円（横ばい）。"
       "Nintendo Storeは通常販売（69,980円・送料無料）で手取り+10,220円。")
MYAMA = ("12/14 16:00時点の大黒屋（12/13更新）：完品（箱有・ホロ有・QR有）88,000円／箱無79,000円で据え置き"
         "（12/12の89,000／80,000から−1,000のまま）。買取商店92,000円（12/3更新のまま）。")
MEDION1 = ("12/14 16:00 pokesoの「シュリンクなし」値で合計：30th 16,300（KURO・マッチョ）＋"
           "ストームエメラルダ 6,200（マッチョ・12/14 08:00値）＋アビスアイ 6,400（ホムラ・同）＋"
           "ニンジャスピナー 6,400（マッチョ・同）＋メガブレイブ 7,300（北斎・同）＋"
           "ブラックボルト 18,000（北斎・16:00値）＝60,600円（30th分を−900、他は08:00値の据え置き）。"
           "1店にまとめ売りすると下がるため下限は55,000円で計算。")
MEDION2 = ("12/14 16:00 pokesoの「シュリンクなし」値で合計：30th 16,300＋ストーム 6,200＋アビス 6,400＋"
           "インフェルノX 13,300（マサイ・08:00値）＋メガシンフォニア 6,400＋ホワイトフレア 17,000＝65,600円"
           "（30th分のみ−900）。下限は59,000円で計算。")

AEON = {
    "id": "other-20261214-aeon-30th",
    "storeIds": [],
    "kind": "online",
    "cat": "poke",
    "ptype": "pokebox",
    "pref": "通販",
    "title": "30th CELEBRATION 20パックセット（イオンスタイルオンライン・再販抽選／イオンカード限定）",
    "msrp": 7194,
    "price": "7,194円（税込・20パックセット＝1BOX）／送料無料（商品本体価格の合計が税込5,500円以上で当社負担・公式ご利用ガイド）",
    "market": {
        "low": 18000,
        "high": 18800,
        "kind": "actual",
        "note": ("12/14 16:00 pokeso（シュリンク付き・31店）：最高18,800円（トレカショップKURO）／"
                 "買取北斎・シンソク18,600円／中央値18,000円。シュリンクなしは最高16,300〜16,500円"
                 "（KURO・マッチョ16,300／高値屋16,500）。")
    },
    "period": "12/15 11:00 〜 12/16 23:59",
    "deadline": "2026-12-16T23:59:00+09:00",
    "announce": "12/23（水）12:00ごろ 当選者のみ登録メールへ（落選連絡なし）",
    "buy": "当選メールのURLから12/23 12:00〜12/24（木）23:59に購入手続き→2027/1/15（金）以降 順次発送（店頭受取不可・日時指定不可・国内配送のみ）",
    "method": "イオンスタイルオンラインの抽選ページへログインし、対象商品の「抽選に申し込む」を押す（応募0円）",
    "cond": ("イオンスタイルオンライン会員／応募者と注文者が同一名義の「イオンマーク付きクレジットカード」払い限定"
             "（デビット・プリペイドは注文取消）／1商品につき1世帯・同一住所1回・各1点まで"
             "（複数アカウント・端末・メールでの応募はすべて無効）／当選発表前の登録メール変更で無効／注文後のキャンセル・返品不可"),
    "needsMember": True,
    "memberNote": "【購入履歴は不要】イオンスタイルオンライン会員＋本人名義のイオンマーク付きクレジットカードが必須",
    "url": "https://aeonretail.com/Page/k-lottery_cardgame.aspx",
    "urlLabel": "🎟️ 抽選ページへ",
    "xUrl": "",
    "xLabel": "",
    "note": ("全国配送の定価抽選（12/15 11:00開始）。送料は税込5,500円以上の注文で無料（7,194円なので無料）。7,194円→18,800円で買取発送800円を引くと実質+10,806円、"
             "シュリンクなし16,300円で計算しても+8,306円で5,000円・10%基準はクリア。"
             "同じ抽選のスペシャルデッキセットMEGA（5,500円）は買取3,500円で赤字、神の支配OP-18（5,755円）は"
             "買取5,800〜6,100円でほぼ逆ザヤのため対象外。"
             "応募規約に「転売目的（オークション・フリマ出品、買取店への持ち込み等）と当店が判断した応募は抽選対象外」と明記あり（楽天ブックスと同じ扱い）。"
             "イオンカード（イオンマーク付きクレジットカード）を持っていないと応募できない。"),
    "foundAt": "2026-12-14T16:00:00+09:00",
    "netProfit": 10806,
}


def upd(it):
    i = it.get('id')
    m30ids = ('rakuten-30th-dec2026', 'luruna-30th-2', 'cherumo-30th-set', 'dmm-30th-dec2026',
              'other-20261212-tcgsuch-30th', 'other-20261207-dandan-30th', 'other-20261208-shimamura-30th',
              'other-20261212-potatoking-30th', 'amazon-30th-invite', 'other-20261208-amiami-30th',
              'pokecen-30th-dec', 'other-20261214-aeon-30th')
    if i in m30ids and 'market' in it:
        it['market']['note'] = M30
        if it['market'].get('high') is not None:
            it['market']['high'] = 18800
        if it['market'].get('low') is not None:
            it['market']['low'] = 18000
    if i == 'rakuten-30th-dec2026':
        it['netProfit'] = 10784
        it['period'] = "12/11 10:00 〜 12/14 09:59（受付終了）"
        it['note'] = (it.get('note') or '') + "／※12/14 09:59で受付終了（当落は販売開始の12/25までにメール）。"
    elif i == 'luruna-30th-2':
        it['netProfit'] = 10140
    elif i == 'cherumo-30th-set':
        it['market']['low'] = 30200
        it['market']['high'] = 31000
        it['market']['note'] = ("12/14 16:00 pokeso：30th BOX 最高18,800円（KURO・シュリンク付き31店）＋"
                                "30th プレミアムデッキ 最高12,200円（買取ギルド・エノキング・ホムラ）＝31,000円。"
                                "BOXのシュリンクなし16,300〜16,500円、デッキの中央値9,500円。")
        it['netProfit'] = 15800
    elif i == 'other-20261212-tcgsuch-30th':
        it['netProfit'] = 9800
        it['note'] = (it.get('note') or '') + "／※12/14 16:00の買取18,800円で再計算：18,800−7,200−送料1,000−発送800＝実質+9,800円。本日23:00締切。"
    elif i == 'other-20261207-dandan-30th':
        it['netProfit'] = 9800
    elif i == 'other-20261208-shimamura-30th':
        it['netProfit'] = 10300
    elif i == 'other-20261212-potatoking-30th':
        it['netProfit'] = 9920
    elif i == 'amazon-30th-invite':
        it['netProfit'] = 10784
        it['note'] = (it.get('note') or '') + "／※12/14 16:00の商品ページでも「Available by invitation」7,216円・販売元Amazon.co.jp（招待リクエスト受付中）。"
    elif i == 'other-20261209-fukufuku-blackbolt':
        it['market']['note'] = MBOLT
        it['market']['high'] = 20500
        it['market']['low'] = 15000
    elif i == 'other-20261209-luruna-infernox':
        it['market']['note'] = MINF
        it['market']['high'] = 15000
        it['netProfit'] = 8200
    elif i == 'nojima-fuku-ps5pro':
        it['market']['note'] = MPS5
        it['resaleCheck']['netProfit'] = 110520
        try:
            for b in it['resaleCheck']['buyers']:
                if b.get('name') == '買取ホムラ':
                    b['price'] = 250100
                elif b.get('name') == '家電市場':
                    b['price'] = 249000
        except Exception:
            pass
    elif i == 'amazon-yamazaki18':
        it['market']['note'] = MYAMA
    elif i == 'aeon-yamazaki18':
        it['market']['note'] = MYAMA + "受付は12/9で終了（記録用）。"
    elif i == 'nintendo-switch2-ml':
        it['market']['note'] = MSW
    elif i == 'other-20261211-dandan-151':
        it['market']['note'] = M151
        it['market']['high'] = 42000
        it['market']['low'] = 22000
        it['netProfit'] = 34600
    elif i == 'other-20261211-dandan-vstar':
        it['market']['note'] = MVSTAR
        it['market']['high'] = 25900
        it['netProfit'] = 18800
    elif i == 'other-20261211-gangi-terrastal':
        it['market']['note'] = MTERA
        it['market']['high'] = 16000
        it['netProfit'] = 9000
    elif i == 'other-20261211-edion-set1':
        it['market']['note'] = MEDION1
        it['market']['high'] = 60600
        it['market']['low'] = 55000
        it['netProfit'] = 22400
    elif i == 'other-20261211-edion-set2':
        it['market']['note'] = MEDION2
        it['market']['high'] = 65600
        it['market']['low'] = 59000
        it['netProfit'] = 27400
    elif i == 'other-20261212-futaba-terafukuoka-30th':
        it['market']['low'] = 15000
        it['market']['high'] = 16300
        it['market']['note'] = ("この店は「BOX商品はシュリンクを剥がしてお渡し」なのでシュリンクなし買取で判定。"
                                "12/14 16:00 pokeso：シュリンクなし最高16,300円（KURO・マッチョ）／高値屋16,500円表記／"
                                "トレカZ 15,000円（シュリンク付きなら最高18,800円）。")
        it['note'] = (it.get('note') or '') + ("／※12/14 16:00のシュリンクなし16,300円で再計算：差額+9,100円−往復交通費3,000円"
                                               "＝実質+6,100円（下限15,000円なら+4,800円）。買取発送800円を足すと+5,300／+4,000円で、"
                                               "下限では5,000円基準割れ。往復約8時間。締切12/15 21:00。")
        it.pop('netProfit', None)
    elif i == 'other-20261214-morimachi-30th':
        it['market']['low'] = 15000
        it['market']['high'] = 16300
        it['market']['note'] = ("この店は「シュリンクを切ってお渡し」なのでシュリンクなし買取で判定。12/14 16:00 pokeso："
                                "シュリンクなし最高16,300円（KURO・マッチョ）／高値屋16,500円表記／トレカZ 15,000円／"
                                "買取北斎15,000円（シュリンク付きなら最高18,800円）。")
        it['note'] = (it.get('note') or '') + ("／※12/14 16:00のシュリンクなし16,300円で再計算：差額+9,100円−往復燃料900円"
                                               "＝実質+8,200円（下限15,000円なら+6,900円）。買取発送800円を足すと+7,400／+6,100円。")
    elif i == 'other-20261213-shiroamall-30th':
        pass
    elif i == 'itoyokado-yamazaki18':
        if '受付は12/13 11:59で終了' not in it['market']['note']:
            it['market']['note'] = it['market']['note'] + "※受付は12/13 11:59で終了（当落12/18）。"
    elif i == 'luruna-pd30-2':
        it['market']['note'] = ("12/14 16:00 pokeso（未開封・14店）：最高12,200円（買取ギルド・エノキング・ホムラ・据え置き）／"
                                "TOP OFFER・コレクターズ11,500円／中央値9,500円。"
                                "定価6,200＋送料660＋買取発送800で最高値でも実質+4,540円＝5,000円基準割れ（中央値なら+1,840円）。")
    return it


path = 'data_other.json'
data = json.load(open(path, encoding='utf-8'))
for it in data:
    upd(it)
if not any(x.get('id') == AEON['id'] for x in data):
    data.append(copy.deepcopy(AEON))
json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('data_other:', len(data))

h = open('index.html', encoding='utf-8').read()
dec = json.JSONDecoder()

spans = []
for m in re.finditer(r'const ITEMS = ', h):
    obj, end = dec.raw_decode(h, m.end())
    spans.append((m.end(), end, obj))
assert len(spans) == 2, len(spans)
for _, _, arr in spans:
    for it in arr:
        upd(it)
    if not any(x.get('id') == AEON['id'] for x in arr):
        arr.append(copy.deepcopy(AEON))
newjson = json.dumps(spans[0][2], ensure_ascii=False)
for s, e, _ in sorted(spans, key=lambda t: -t[0]):
    h = h[:s] + newjson + h[e:]

h = h.replace("DATA_AT = new Date('2026-12-14T08:00:00+09:00')", "DATA_AT = new Date('2026-12-14T16:00:00+09:00')")
h = h.replace('情報は2026-12-14 08:00時点', '情報は2026-12-14 16:00時点')
h = h.replace('<p>データ基準：<b>2026年12月14日（月）08:00 JST</b>。', '<p>データ基準：<b>2026年12月14日（月）16:00 JST</b>。')
h = h.replace('既存案件は12/14 08:00時点', '既存案件は12/14 16:00時点')

NEWK = ('<p><span class="k">基準割れ（2026/12/14 16:00時点の受付中）</span>：30thプレミアムデッキ（Luruna・ポケセン）実質+4,540円（中央値なら+1,840円）／'
        'ハドウシーカー Amazon招待 −800〜−100円／POTATO KING ハドウシーカー −880円・ニンジャスピナー +20円／'
        'イオンのスペシャルデッキセットMEGA 5,500円は買取3,500円で赤字、神の支配OP-18 5,755円は買取5,800〜6,100円でほぼ逆ザヤ。<br>'
        '<span class="k">下限で基準割れ</span>：フタバ図書TERA粕屋町の30thはシュリンクなし15,000〜16,300円で実質+4,800〜+6,100円（買取発送800円込みで+4,000〜+5,300円）＝下限では基準割れ、往復約8時間。<br>'
        '30th BOXは12/14 08:00の20,000円から18,800円へ下落（シュリンクなし16,300円、30日前22,500円→−16.4%）。<br>'
        '<span class="k">締切済み</span>：楽天ブックス30th（12/14 09:59終了・当選なら+10,784円）／イトーヨーカドー洋酒抽選（12/13 11:59終了。山崎18年+12,240／イトーヨーカドー響21年（箱なし買取59,500円）−8,260円／白州18年（箱なし62,000〜65,000円）−5,760〜−2,760円）／'
        'TSUTAYA中津 ワンピST-37/38（12/13 23:59・利益幅なし）／TSUTAYA積文館シュロアモール 30th（LivePocketで12/13 21:45受付終了）／'
        'しまむら30th（12/13 23:00）／福福トレカ ブラックボルト（12/13 23:59）／ノジマ福袋No.3 PS5 Pro（12/13 23:59・当選なら実質+11.0万円）／'
        'トレカショップDANDAN 30th（12/13 23:59）。<b>どれも応募は無料</b>で、買うのは当選後だけです。</p>')
h2, n = re.subn(r'<p><span class="k">基準割れ（2026/12/14 08:00時点の受付中）</span>.*?</p>', NEWK, h, flags=re.S)
assert n == 2, n
h = h2
open('index.html', 'w', encoding='utf-8').write(h)
print('index items:', len(spans[0][2]))
