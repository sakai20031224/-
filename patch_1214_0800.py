# -*- coding: utf-8 -*-
"""12/14 08:00回: 相場を12/14 08:00値へ更新し、大分市・TSUTAYA森町店の30th新春再販抽選を追加。"""
import json, re, copy

M30 = ("12/14 08:00 pokeso（シュリンク付き・33店）：最高20,000円（トレカマフィア）／買取エノキング19,200円／"
       "19,000円が5店（買取当番・Plus・BASE・シンソク・買取オク）／中央値18,500円、価格帯13,000〜20,000円"
       "（12/13 16:00と同値。30日前22,500円→−11.1%）。シュリンクなしは最高17,200円（買取マッチョ）／"
       "トレカZ 16,800円／買取オク・TOP OFFER 16,000円。")
MBOLT = ("12/14 08:00 pokeso（シュリンク付き・24店）：最高21,500円（トレカマフィア）／買取ミナト20,500円／"
         "携帯空間20,200円／買取マッチョ・ミライ・エノキング20,000円／中央値19,300円"
         "（12/13の21,200から+300。30日前24,000円→−10.4%）。シュリンクなしは最高18,000円（買取マッチョ・買取北斎）。")
M151 = ("12/14 08:00 pokeso（シュリンク付き・29店）：最高45,000円（トレカマフィア）／買取BASE 42,500円／"
        "ラントゥ・携帯空間・トレカマサイ・TOP OFFER 42,000円／中央値38,000円前後（横ばい）。"
        "シュリンクなしは最高39,000円（トレカマサイ）。")
MVSTAR = ("12/14 08:00 pokeso（シュリンク付き・29店）：最高25,900円（買取BASE・トレカマサイ）／"
          "KURO・マフィア・エノキング・携帯空間・ラントゥ・モバイル一番25,000円／中央値24,000円。"
          "RUVO（12/13・12店）でも25,900円で裏取り。前回pokesoの商品ページが404だった分を今回は取得できた。")
MTERA = ("12/14 08:00 pokeso（30店）：最高17,200円（トレカマフィア）／買取コレクターズ・トレカラウンジ16,000円／"
         "中央値14,500円（横ばい）。シュリンクなしは最高14,200円（買取EXPO）。")
MINF = ("12/14 08:00 pokeso（31店）：最高15,800円（トレカマフィア）／買取ミナト・ミライ15,000円／"
        "中央値13,500円（横ばい）。シュリンクなしは最高13,300円（トレカマサイ）。")
MPS5 = ("12/14 08:00 pokeso（PS5 17機種・新品未開封）：CFI-7100B01 最高250,200円"
        "（買取エノキング250,100／森森250,000／SY 249,000／携帯空間・買取ルデヤ248,500）／"
        "旧型CFI-7000B01 最高250,100円。12/13 16:00の250,200から横ばい。"
        "入口（定価・抽選）は12/13 23:59のノジマ福袋で終了し、いまは受付中の抽選0件・先着の再入荷待ち（入荷Now 12/14）。")
MSW = ("12/14 08:00 pokeso（新品未開封・29店）：最高82,000円（ドラゴンモバイル・買取ポケット）／"
       "TOP OFFER 81,800円／BASE 81,700円／中央値81,000円（横ばい）。"
       "Nintendo Storeは通常販売（69,980円・送料無料・10/31時点でSwitchプレイ50時間以上の条件）で手取り+10,220円。")
MYAMA = ("12/14 08:00時点の大黒屋（12/13更新）：完品（箱有・ホロ有・QR有）88,000円／箱無79,000円"
         "（12/12の89,000／80,000から−1,000）。買取商店92,000円（12/3更新のまま）。")
MGR = ("12/14 08:00 pokeso（13店）：最高256,300円（携帯空間・家電市場）／買取楽園256,000円／"
       "SY・買取一丁目255,000円／中央値245,000円（横ばい）。次回のWEB抽選は未発表"
       "（GR SPACE TOKYOは東京店頭受取・本人確認のため不可）。11月分の2次当落は12/15。")
MEDION1 = ("12/14 08:00 pokesoの「シュリンクなし」最高値で合計：30th 17,200（買取マッチョ）＋"
           "ストームエメラルダ 6,200（買取マッチョ）＋アビスアイ 6,400（買取ホムラ）＋"
           "ニンジャスピナー 6,400（買取マッチョ）＋メガブレイブ 7,300（買取北斎）＋"
           "ブラックボルト 18,000（買取マッチョ）＝61,500円（12/13 16:00の61,800から−300）。"
           "1店にまとめ売りすると下がるため下限は55,000円で計算。")
MEDION2 = ("12/14 08:00 pokesoの「シュリンクなし」最高値で合計：30th 17,200＋ストーム 6,200＋アビス 6,400＋"
           "インフェルノX 13,300＋メガシンフォニア 6,400＋ホワイトフレア 17,000＝66,500円"
           "（12/13 16:00と同値）。下限は59,000円で計算。")

MORI = {
    "id": "other-20261214-morimachi-30th",
    "storeIds": ["tsutaya-morimachi"],
    "kind": "store",
    "cat": "poke",
    "ptype": "pokebox",
    "pref": "大分",
    "area": "大分市森町",
    "title": "30th CELEBRATION 1BOX（TSUTAYA森町店・新春再販抽選／シュリンク外し）",
    "msrp": 7200,
    "price": "7,200円（税込・定価・1BOX20パック）／当選後に店頭で支払い",
    "market": {
        "low": 16000,
        "high": 17200,
        "kind": "actual",
        "note": ("この店は「シュリンクを切ってお渡し」なのでシュリンクなし買取で判定。12/14 08:00 pokeso："
                 "シュリンクなし最高17,200円（買取マッチョ）／トレカZ 16,800円／買取オク・TOP OFFER 16,000円／"
                 "買取北斎15,000円（シュリンク付きなら最高20,000円）。")
    },
    "period": "12/13 10:30 〜 12/20 12:00",
    "deadline": "2026-12-20T12:00:00+09:00",
    "announce": "12/21（月）12:00以降 予定（LivePocketの結果画面・当選者のみ）",
    "buy": "2027/1/1（金）10:00〜1/3（日）の取り置き3日間に店頭で購入（Vポイントカード＋顔写真付き本人確認書類が必須・代理購入不可）",
    "method": "LivePocketの抽選ページから応募（会員登録のみ・応募0円）",
    "cond": ("1人1回・1BOX／購入時にVポイントカードと顔写真付き本人確認書類（免許証・学生証・マイナンバーカード等）を提示／"
             "代理購入不可・チケット譲渡不可／同一商品への複数応募は全件無効／BOXはシュリンクを外してお渡し"),
    "needsMember": True,
    "memberNote": "【購入履歴は不要】LivePocket会員登録＋店頭受取（Vポイントカード・本人確認書類）",
    "url": "https://livepocket.jp/e/bl-89",
    "urlLabel": "🎟️ LivePocket（応募）",
    "xUrl": "",
    "xLabel": "",
    "note": ("大分県内で唯一受付中のポケカBOX抽選（12/13 10:30開始・12/20 12:00締切）。"
             "店は大分市大字森町181-1（アクロスプラザ森町・鶴崎駅から徒歩約21分）で、自宅から下道 片道約45km・約1時間30分（概算）。"
             "シュリンクを外して渡すのでシュリンクなし買取17,200円で計算し、差額+10,000円から往復燃料約900円と買取発送800円を引いて"
             "実質+8,300円（下限16,000円でも+7,100円）。応募はネット完結・無料で、当選しなければ運転ゼロ。"
             "※12/13 16:00回に「pokesoの大分県表記は誤りで実際は静岡県」として除外したが、ポケモン公式の取扱店舗検索"
             "（大分県大分市大字森町181番地1）・LivePocketの会場表記・トレカの地図で大分市の店と確認できたため、誤りを訂正して掲載する。"),
    "foundAt": "2026-12-14T08:00:00+09:00",
    "pickup": "store"
}

STORE = {
    "id": "tsutaya-morimachi",
    "name": "TSUTAYA 森町店（トレカコーナー）",
    "pref": "大分",
    "area": "大分市森町",
    "addr": "大分県大分市大字森町181-1 アクロスプラザ森町",
    "lat": 33.2458,
    "lng": 131.6873,
    "down": {"min": 90, "km": 45, "note": "国道213号・国道10号 経由（概算）"},
    "hw": {"min": 59, "km": 63.0, "toll": 1200, "note": "日出バイパス＋東九州道 大分米良IC（Google 12/14・ETC概算）"},
    "routeNote": ("Googleマップ車ルート 2026-12-14 08:00出発：高速ルートは63.0km・約59分（日出バイパス＋東九州道・大分米良IC）。"
                  "下道（国道213号・国道10号）は約45km・約1時間30分の概算（未実測）。時短31分×往復の価値約1,160円＋燃料差−360円＝約800円 < 往復ETC約2,400円なので下道を採用。")
}


def upd(it):
    i = it.get('id')
    if i in ('rakuten-30th-dec2026', 'luruna-30th-2', 'cherumo-30th-set', 'dmm-30th-dec2026',
             'other-20261212-tcgsuch-30th', 'other-20261207-dandan-30th', 'other-20261208-shimamura-30th',
             'other-20261212-potatoking-30th', 'amazon-30th-invite'):
        if 'market' in it:
            it['market']['note'] = M30
            if it.get('market', {}).get('high') is not None:
                if it['market'].get('low') and it['market']['low'] > 16000:
                    it['market']['low'] = min(it['market']['low'], 18800)
                it['market']['high'] = 20000
    if i == 'rakuten-30th-dec2026':
        it['netProfit'] = 11984
        it['period'] = "12/11 10:00 〜 12/14 09:59（本日締切）"
        it['note'] = (it.get('note') or '') + "／※12/14 09:59締切。商品ページで抽選受付中を確認（販売12/25 10:00〜12/29 23:59・12月下旬発送）。"
    elif i == 'luruna-30th-2':
        it['netProfit'] = 11340
        it['market']['low'] = 18800
    elif i == 'cherumo-30th-set':
        it['market']['low'] = 28300
        it['market']['high'] = 32200
        it['market']['note'] = ("12/14 08:00 pokeso：30th BOX 最高20,000円（トレカマフィア・シュリンク付き33店）＋"
                                "30th プレミアムデッキ 最高12,200円（買取ギルド・エノキング・ホムラ）＝32,200円（横ばい）。"
                                "BOXのシュリンクなし17,200円、デッキの中央値9,500円。")
        it['netProfit'] = 17000
    elif i == 'other-20261212-tcgsuch-30th':
        it['netProfit'] = 11000
        it['price'] = "7,200円（税込・定価）＋送料1,000円（ヤマト宅急便・全国一律／商品ページで確認）"
        it['note'] = (it.get('note') or '') + "／※12/14 商品ページで送料を確認：ヤマト宅急便は全国一律1,000円（九州も同額）。手取りは20,000−7,200−1,000−800＝+11,000円。本日23:00締切。"
    elif i == 'other-20261207-dandan-30th':
        it['netProfit'] = 11000
    elif i == 'other-20261208-shimamura-30th':
        it['netProfit'] = 11500
    elif i == 'other-20261212-potatoking-30th':
        it['netProfit'] = 11120
    elif i == 'amazon-30th-invite':
        it['netProfit'] = 11984
        it['note'] = (it.get('note') or '') + "／※12/14 08:00の商品ページで「Available by invitation」7,216円・販売元Amazon.co.jpを再確認（招待リクエスト受付中）。"
    elif i == 'other-20261209-fukufuku-blackbolt':
        it['market']['note'] = MBOLT
        it['market']['high'] = 21500
        it['netProfit'] = 13900
    elif i == 'other-20261209-luruna-infernox':
        it['market']['note'] = MINF
        it['market']['high'] = 15800
        it['netProfit'] = 9000
    elif i == 'nojima-fuku-ps5pro':
        it['market']['note'] = MPS5 + "PS5 Pro福袋（No.3）は受付が12/13 23:59で終了したため、次回の同種抽選の基準用に残す。"
        it['resaleCheck']['netProfit'] = 109720
        try:
            for b in it['resaleCheck']['buyers']:
                if b.get('name') == '買取ホムラ':
                    b['price'] = 250200
                elif b.get('name') == '家電市場':
                    b['price'] = 248000
        except Exception:
            pass
    elif i == 'amazon-yamazaki18':
        it['market']['note'] = MYAMA
        it['market']['low'] = 79000
        it['market']['high'] = 92000
        it['resaleCheck']['netProfit'] = 19900
        try:
            for b in it['resaleCheck']['buyers']:
                if b.get('name') == '大黒屋':
                    b['price'] = 88000
        except Exception:
            pass
    elif i == 'aeon-yamazaki18':
        it['market']['note'] = MYAMA + "受付は12/9で終了（記録用）。"
    elif i == 'nintendo-switch2-ml':
        it['market']['note'] = MSW
        it['market']['low'] = 81000
        it['market']['high'] = 82000
        it['resaleCheck']['netProfit'] = 10220
    elif i == 'other-20261211-dandan-151':
        it['market']['note'] = M151
        it['market']['high'] = 45000
        it['market']['low'] = 39000
        it['netProfit'] = 37600
    elif i == 'other-20261211-dandan-vstar':
        it['market']['note'] = MVSTAR
        it['market']['high'] = 25900
        it['market']['low'] = 24000
        it['netProfit'] = 18800
    elif i == 'other-20261211-gangi-terrastal':
        it['market']['note'] = MTERA
        it['market']['high'] = 17200
    elif i == 'other-20261211-edion-set1':
        it['market']['note'] = MEDION1
        it['market']['high'] = 61500
        it['market']['low'] = 55000
        it['netProfit'] = 23300
    elif i == 'other-20261211-edion-set2':
        it['market']['note'] = MEDION2
        it['market']['high'] = 66500
        it['market']['low'] = 59000
        it['netProfit'] = 28300
    elif i == 'other-20261212-futaba-terafukuoka-30th':
        it['market']['low'] = 16000
        it['market']['high'] = 17200
        it['market']['note'] = ("この店は「BOX商品はシュリンクを剥がしてお渡し」なのでシュリンクなし買取で判定。12/14 08:00 pokeso："
                                "シュリンクなし最高17,200円（買取マッチョ）／トレカZ 16,800円／買取オク・TOP OFFER 16,000円"
                                "（シュリンク付きなら最高20,000円）。")
        it['note'] = (it.get('note') or '') + "／※12/14 08:00のシュリンクなし最高17,200円で再計算：差額+10,000円−往復交通費3,000円＝実質+7,000円（下限16,000円なら+5,800円）。締切12/15 21:00。"
        it.pop('netProfit', None)
    elif i == 'other-20261213-shiroamall-30th':
        it['note'] = (it.get('note') or '') + ("／※受付終了を確認：LivePocketのページは「End of sales／Entry period over」で、"
                                               "販売受付は12/13 21:45で終了（集約サイトは12/14 21:00と表示しているがLivePocketが正）。")
    elif i == 'itoyokado-yamazaki18':
        if '受付は12/13 11:59で終了' not in it['market']['note']:
            it['market']['note'] = it['market']['note'] + "※受付は12/13 11:59で終了（当落12/18）。"
    elif i == 'luruna-pd30-2':
        it['market']['note'] = ("12/14 08:00 pokeso（未開封・14店）：最高12,200円（買取ギルド・エノキング・ホムラ）／"
                                "TOP OFFER・コレクターズ11,500円／中央値9,500円（横ばい）。"
                                "定価6,200＋送料660＋買取発送800で最高値でも実質+4,540円＝5,000円基準割れ（中央値なら+1,840円）。")
    return it


# --- data_other.json ---
path = 'data_other.json'
data = json.load(open(path, encoding='utf-8'))
for it in data:
    upd(it)
if not any(x.get('id') == MORI['id'] for x in data):
    data.append(copy.deepcopy(MORI))
json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('data_other:', len(data))

# --- index.html ---
h = open('index.html', encoding='utf-8').read()

# STORES 追加（2箇所）
dec = json.JSONDecoder()
stores = None
for m in reversed(list(re.finditer(r'const STORES = ', h))):
    arr, send = dec.raw_decode(h, m.end())
    stores = arr
    if not any(s.get('id') == STORE['id'] for s in arr):
        arr.append(copy.deepcopy(STORE))
        h = h[:m.end()] + json.dumps(arr, ensure_ascii=False) + h[send:]
        print('store added')

spans = []
for m in re.finditer(r'const ITEMS = ', h):
    obj, end = dec.raw_decode(h, m.end())
    spans.append((m.end(), end, obj))
assert len(spans) == 2, len(spans)
for _, _, arr in spans:
    for it in arr:
        upd(it)
    if not any(x.get('id') == MORI['id'] for x in arr):
        arr.append(copy.deepcopy(MORI))
newjson = json.dumps(spans[0][2], ensure_ascii=False)
for s, e, _ in sorted(spans, key=lambda t: -t[0]):
    h = h[:s] + newjson + h[e:]

h = h.replace("DATA_AT = new Date('2026-12-13T16:00:00+09:00')", "DATA_AT = new Date('2026-12-14T08:00:00+09:00')")
h = h.replace('情報は2026-12-13 16:00時点', '情報は2026-12-14 08:00時点')
h = h.replace('<p>データ基準：<b>2026年12月13日（日）16:00 JST</b>。', '<p>データ基準：<b>2026年12月14日（月）08:00 JST</b>。')
h = h.replace('既存案件は12/13 16:00時点', '既存案件は12/14 08:00時点')

old_k = ('<p><span class="k">基準割れ（2026/12/13 16:00時点の受付中）</span>：30thプレミアムデッキ（Luruna・ポケセン）実質+4,540円（中央値なら+1,840円）／ハドウシーカー Amazon招待 −800〜−100円／POTATO KING ハドウシーカー −880円・ニンジャスピナー +20円／ノジマ福袋No.4 Switch2 日本語・国内専用（62,027円）は買取37,000〜42,000円で赤字／ノジマ福袋No.2 PS5＋ディスクドライブ（59,980円）は型番不明で判定保留。<br><span class="k">締切済み</span>：イトーヨーカドー洋酒抽選（12/13 11:59終了。山崎18年は+12,240／イトーヨーカドー響21年（箱なし買取59,500円）−8,260円／白州18年（箱なし62,000〜65,000円）−5,760〜−2,760円）／TSUTAYA中津 ワンピST-37/38（12/13 23:59・利益幅なし）。<b>どれも応募は無料</b>で、買うのは当選後だけです。</p>')
new_k = ('<p><span class="k">基準割れ（2026/12/14 08:00時点の受付中）</span>：30thプレミアムデッキ（Luruna・ポケセン）実質+4,540円（中央値なら+1,840円）／'
         'ハドウシーカー Amazon招待 −800〜−100円／POTATO KING ハドウシーカー −880円・ニンジャスピナー +20円／'
         'フタバ図書TERA粕屋町の30th（シュリンクなし17,200円−往復交通費3,000円）は+5,800〜+7,000円で届くが往復約8時間。<br>'
         '<span class="k">締切済み</span>：イトーヨーカドー洋酒抽選（12/13 11:59終了。山崎18年+12,240／イトーヨーカドー響21年（箱なし買取59,500円）−8,260円／白州18年（箱なし62,000〜65,000円）−5,760〜−2,760円）／'
         'TSUTAYA中津 ワンピST-37/38（12/13 23:59・利益幅なし）／TSUTAYA積文館シュロアモール 30th（LivePocketで12/13 21:45受付終了）／'
         'しまむら30th（12/13 23:00）／福福トレカ ブラックボルト（12/13 23:59）／ノジマ福袋No.3 PS5 Pro（12/13 23:59・当選なら実質+10.9万円）／'
         'トレカショップDANDAN 30th（12/13 23:59）。<b>どれも応募は無料</b>で、買うのは当選後だけです。</p>')
assert old_k in h
h = h.replace(old_k, new_k)
open('index.html', 'w', encoding='utf-8').write(h)
print('index items:', len(spans[0][2]), 'stores:', len(stores))
