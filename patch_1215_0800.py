# -*- coding: utf-8 -*-
"""12/15 08:00回: 相場を12/15 08:00値へ更新し、ドラゴンスター通販30th・TSUTAYA別府上人ヶ浜店30th・TSUTAYA中津店30thを追加。"""
import json, re, copy

M30 = ("12/15 08:00 pokeso（シュリンク付き・30店）：最高19,000円（買取エノキング）／"
       "トレカショップKURO 18,800円／買取北斎・シンソク18,600円／トレカZ 18,500円／"
       "トレカマサイ・買取コレクターズ・TOP OFFER・ギルド・当番・ホムラ・トレカラウンジ18,500円／"
       "中央値18,000円、価格帯13,000〜19,000円（12/14 16:00の18,800から+200。30日前22,500円→−15.6%）。"
       "シュリンクなしは最高16,300円（トレカショップKURO・買取マッチョ）／トレカZ・買取北斎15,000円／"
       "ペリペリなしは最高14,000円（トレカマサイ・マッチョ）。")
MBOLT = ("12/15 08:00 pokeso（シュリンク付き・25店）：最高20,500円（買取ミナト）／携帯空間20,200円／"
         "買取ミライ20,000円／買取北斎・一丁目・KURO 19,500円／森森19,200円／中央値19,300円"
         "（12/14 16:00と同値。30日前23,000円→−10.9%）。シュリンクなしは最高18,000円（買取北斎）。")
M151 = ("12/15 08:00 pokeso（シュリンク付き・27店）：最高42,000円（トレカマサイ・携帯空間・TOP OFFER・ラントゥ）／"
        "森森買取41,800円／モバイル一番40,500円／買取ミライ40,000円／中央値38,700円"
        "（12/14 16:00と同値。30日前45,200円→−7.1%）。シュリンクなしは最高39,000円（トレカマサイ）。")
MVSTAR = ("12/15 08:00 pokeso（シュリンク付き・24店）：最高25,900円（トレカマサイ・据え置き）／"
          "トレカショップKURO 25,300円／モバイル一番・ラントゥ・シンソク・携帯空間25,000円／中央値24,500円。"
          "買取ホムラ（12/14 12:03）でもシュリンク有24,900円で裏取り。")
MTERA = ("12/15 08:00 買取レッド・カードラッシュ最高15,500円（6〜19店比較）／買取ホムラ15,100円／"
         "買取一丁目15,000円／森森買取14,900円／中央値14,950円、価格帯12,700〜15,500円"
         "（12/14 16:00の16,000から−500。30日で−1,000円）。シュリンクなしは最高14,200円（買取EXPO・12/14値）。")
MINF = ("12/15 08:00 pokeso（シュリンク付き・29店）：最高15,000円（買取エノキング・トレカマサイ・ミナト・ミライ・"
        "トレカバンク・北斎）／買取ホムラ14,800円／中央値14,250円、価格帯11,800〜15,000円"
        "（12/14 16:00と同値。30日前16,700円→−10.2%）。シュリンクなしは最高13,500円（トレカマサイ）。")
MPS5 = ("12/15 08:00時点（買取サーチ12/15 00:08・買取レーダー12/14 20:58・森森買取12/15・新品未開封）："
        "CFI-7100B01 最高251,100円（買取ホムラ・買取ギルド）／森森・携帯空間・TOJO・ルデヤ・ドラゴンモバイル251,000円／"
        "買取wiki・トゥインクル250,800円／中央値250,700円（12/14 16:00の251,000から+100）。"
        "受付中の抽選は0件（入荷Now 12/15「現在受付中のストアはありません」・ソニーストアは10/7で受付終了、次回未発表）。")
MSW = ("12/15 08:00 pokeso（新品未開封・28店）：最高82,000円（ドラゴンモバイル・買取ポケット）／"
       "TOP OFFER 81,800円／TOJO・ルデヤ・SY・JCKA・エノキング81,500円／中央値81,000円（横ばい）。"
       "Nintendo Storeは通常販売（69,980円・送料無料）で手取り+10,220円。")
MYAMA = ("12/15 08:00時点の大黒屋（12/14更新）：完品（箱有・ホロ有・QR有）88,000円／箱無79,000円で据え置き。"
         "買取商店92,000円（12/3更新のまま）。")
MEDION1 = ("12/15 08:00 pokesoの「シュリンクなし」値で合計：30th 16,300（KURO・マッチョ）＋"
           "ストームエメラルダ 6,200＋アビスアイ 6,400＋ニンジャスピナー 6,400＋メガブレイブ 7,300＋"
           "ブラックボルト 18,000（北斎）＝60,600円（30th・ブラックボルト以外は12/14 08:00値の据え置き）。"
           "1店にまとめ売りすると下がるため下限は55,000円で計算。")
MEDION2 = ("12/15 08:00 pokesoの「シュリンクなし」値で合計：30th 16,300＋ストーム 6,200＋アビス 6,400＋"
           "インフェルノX 13,500（マサイ）＋メガシンフォニア 6,400＋ホワイトフレア 17,000＝65,800円"
           "（インフェルノXを12/14 08:00の13,300から+200）。下限は59,000円で計算。")

STORES_NEW = {
    "id": "tsutaya-beppu",
    "name": "TSUTAYA 別府上人ヶ浜店（トレカコーナー）",
    "pref": "大分",
    "area": "別府",
    "addr": "大分県別府市上人ケ浜町806-1",
    "lat": 33.31158,
    "lng": 131.50088,
    "down": {"min": 34, "km": 21.0, "note": "国道213号・国道10号"},
    "hw": {"min": 31, "km": 21.7, "toll": 0, "note": "杵築IC→大分空港道路（無料）→国道213号"},
    "routeNote": ("Googleマップ車ルート 2026-12-15 10:00出発：下道（国道213号・国道10号）21.0km・約34分／"
                  "大分空港道路経由21.7km・約31分（大分空港道路は無料区間のためETC料金0円）。"
                  "時短3分×往復＝約113円＋燃料差−140円なので高速を使う利得はなく下道を採用。"),
}

DORASUTA = {
    "id": "other-20261215-dorasuta-30th",
    "storeIds": [],
    "kind": "online",
    "cat": "poke",
    "ptype": "pokebox",
    "pref": "通販",
    "title": "30th CELEBRATION BOX（ドラゴンスター通販・12月下旬再販分の抽選販売）",
    "msrp": 7200,
    "price": "7,200円（定価・税込1BOX20パック）＋送料800円（佐川急便 全国一律・公式特商法表記）",
    "market": {"low": 18000, "high": 19000, "kind": "actual", "note": M30},
    "period": "12/14 22:00 〜 12/16 23:59",
    "deadline": "2026-12-16T23:59:00+09:00",
    "announce": "12/17（木）／購入期間 12/17（木）〜12/23（水）",
    "buy": "当選後にメンバーサービスの抽選申込ページから購入手続き（事前入金制）→12月下旬に入荷でき次第 順次発送",
    "method": "ドラゴンスター メンバーサービス（会員サイト／公式アプリ）の抽選申込みページで対象商品を選ぶ",
    "cond": ("ドラゴンスター メンバーサービス会員（要ログイン）／1人1BOX・1人1アカウント／"
             "店頭受取の別募集とは別枠／事前入金制のため当選後は期限までの入金が必要"),
    "needsMember": True,
    "memberNote": "【購入履歴は不要】ドラゴンスター メンバーサービス会員（登録無料）",
    "url": "https://dorasuta.membercard.jp/lottery",
    "urlLabel": "🎟️ 抽選ページへ",
    "xUrl": "https://x.com/ds_ecommerce",
    "xLabel": "𝕏 通販アカウント",
    "note": ("全国配送の定価抽選（12/14 22:00開始）。19,000−7,200−送料800−買取発送800＝実質+10,200円で"
             "5,000円・10%基準クリア。シュリンク付き未開封のBOXが届くのでシュリンクなし価格に下がらない。"
             "応募ページ（dorasuta.membercard.jp）はCloudflareで403のため直接開けず、価格・日程は"
             "トレカ日和・ポケカ抽選図鑑・トレカデイリー・入荷Nowの4件で一致を確認（公式画面での最終確認は未了）。"
             "会員登録が無料ですぐ済むので、締切12/16 23:59までに登録→応募まで進められる。"),
    "foundAt": "2026-12-15T08:00:00+09:00",
    "netProfit": 10200,
}

BEPPU = {
    "id": "other-20261215-beppu-30th",
    "storeIds": ["tsutaya-beppu"],
    "kind": "store",
    "cat": "poke",
    "ptype": "pokebox",
    "pref": "大分",
    "area": "別府",
    "title": "30th CELEBRATION 1BOX（TSUTAYA別府上人ヶ浜店・新春初売の抽選販売／シュリンクカット渡し）",
    "msrp": 7200,
    "price": "7,200円（定価・税込1BOX20パック。告知画像に価格の記載がないため定価ベースで計算）",
    "market": {"low": 15000, "high": 16300, "kind": "actual",
               "note": ("この店は「シュリンクはカットしてお渡し」なのでシュリンクなし買取で判定。12/15 08:00 pokeso："
                        "シュリンクなし最高16,300円（KURO・マッチョ）／トレカZ・買取北斎15,000円／買取オク15,000円"
                        "（シュリンク付きなら最高19,000円・エノキング）。")},
    "period": "12/14 16:00 〜 12/20 22:59",
    "deadline": "2026-12-20T22:59:00+09:00",
    "announce": "12/23（水）夕方以降 予定",
    "buy": ("当選後に2027/1/1（金・祝）〜1/3（日）の3日間で店頭購入"
            "（営業時間 1/1 12:00〜21:00・1/2 10:00〜22:00・1/3 10:00〜23:00／当店のみの対応）"),
    "method": "LivePocket抽選。店内掲示の2次元コード、または告知のURLから応募（応募0円・フォーム内の注意事項に同意）",
    "cond": "お一人様1BOX／シュリンクはカットしてお渡し／お申込みフォーム内の注意事項への同意が必要／当店のみの対応",
    "needsMember": True,
    "memberNote": "【購入履歴は不要】LivePocketアカウント（応募は無料）",
    "url": "https://x.com/T_BEPPU_TCG/status/2132347609058836532",
    "urlLabel": "𝕏 店の告知（応募URL）",
    "xUrl": "",
    "xLabel": "",
    "note": ("大分県内で受付中のポケカBOX抽選（12/14 16:00開始）。店内掲示の2次元コードか告知のURLから"
             "ネットで応募でき、当選した時だけ別府まで1往復（杵築から下道21.0km・約34分、往復燃料420円）。"
             "シュリンクカット渡しなのでシュリンクなし16,300円で計算して実質+8,680円（下限15,000円なら+7,380円）＝"
             "5,000円・10%基準クリア。同じ抽選でMEGAドリームex（定価5,500円）も同時受付中で、"
             "シュリンクなし買取9,900〜10,500円。単体では差額4,400〜5,000円−交通費で基準割れだが、"
             "30thと2点そろって当選すれば1往復で+13,000円前後になる。"),
    "foundAt": "2026-12-15T08:00:00+09:00",
    "pickup": "store",
}

NAKATSU = {
    "id": "other-20261215-nakatsu-30th",
    "storeIds": ["nakatsu"],
    "kind": "store",
    "cat": "poke",
    "ptype": "pokebox",
    "pref": "大分",
    "area": "中津",
    "title": "30th CELEBRATION 1BOX（TSUTAYA中津店トレカコーナー・補充抽選／店頭QR）",
    "msrp": 7200,
    "price": "7,200円（定価・税込。告知に価格・状態の記載がないため定価ベースで計算）",
    "market": {"low": 15000, "high": 19000, "kind": "actual",
               "note": ("シュリンクの扱いが告知に記載されていないため両方で計算。シュリンク付きなら最高19,000円"
                        "（買取エノキング）／シュリンクカットならシュリンクなし最高16,300円（KURO・マッチョ）。"
                        "12/15 08:00 pokeso。")},
    "period": "12/14 〜 12/20（終日・時刻の記載なし）",
    "deadline": "2026-12-20T23:59:00+09:00",
    "announce": "12/22（火）",
    "buy": "当選後に12/24（木）〜12/27（日）の4日間で店頭購入（来店のみ）",
    "method": "当店トレカコーナーの柱に掲示のQRコードから応募（LivePocket）",
    "cond": "1人1回／店頭受取・来店購入のみ／応募用QRは店頭掲示のみ（電話・メールでの案内なし）",
    "needsMember": True,
    "memberNote": "【購入履歴は不要】LivePocketアカウント＋店頭のQRから応募",
    "url": "https://chusen-board.com/shop/tsutaya/",
    "urlLabel": "📋 抽選情報（応募は店頭QR）",
    "xUrl": "",
    "xLabel": "",
    "note": ("大分県中津市の補充抽選。応募（店頭QR）と購入で往復2回が必要で、下道55.8km・約1時間20分・"
             "往復燃料1,100円/回。シュリンク付き19,000円なら差額+11,800−2,200＝+9,600円、"
             "シュリンクカット16,300円なら+9,100−2,200＝+6,900円で、どちらでも5,000円基準は残る。"
             "ただし価格とシュリンクの扱いが告知に無く、集約サイトでも店頭QR・Web応募の記載が割れている（要確認）。"),
    "foundAt": "2026-12-15T08:00:00+09:00",
    "pickup": "store",
}

M30IDS = ('rakuten-30th-dec2026', 'luruna-30th-2', 'cherumo-30th-set', 'dmm-30th-dec2026',
          'other-20261212-tcgsuch-30th', 'other-20261207-dandan-30th', 'other-20261208-shimamura-30th',
          'other-20261212-potatoking-30th', 'amazon-30th-invite', 'other-20261208-amiami-30th',
          'pokecen-30th-dec', 'other-20261214-aeon-30th')


def upd(it):
    i = it.get('id')
    if i in M30IDS and 'market' in it:
        it['market']['note'] = M30
        if it['market'].get('high') is not None:
            it['market']['high'] = 19000
        if it['market'].get('low') is not None:
            it['market']['low'] = 18000
        if isinstance(it.get('netProfit'), (int, float)):
            it['netProfit'] = it['netProfit'] + 200
    if i == 'cherumo-30th-set':
        it['market']['high'] = 31200
        it['market']['note'] = ("12/15 08:00 pokeso：30th BOX 最高19,000円（買取エノキング・シュリンク付き30店）＋"
                                "30th プレミアムデッキ 最高12,200円（買取ギルド・エノキング・ホムラ）＝31,200円。"
                                "BOXのシュリンクなし16,300円、デッキの中央値9,500円。")
    elif i == 'rakuten-30th-dec2026':
        it['period'] = "12/11 10:00 〜 12/14 09:59（受付終了）"
    elif i == 'other-20261212-tcgsuch-30th':
        it['note'] = (it.get('note') or '') + "／※12/15 08:00の買取19,000円なら18,800時点の+9,800から+200＝実質+10,000円。"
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
        it['resaleCheck']['netProfit'] = 110620
        try:
            for b in it['resaleCheck']['buyers']:
                if b.get('name') == '買取ホムラ':
                    b['price'] = 251100
                elif b.get('name') == '家電市場':
                    b['price'] = 249000
        except Exception:
            pass
    elif i == 'amazon-yamazaki18':
        it['market']['note'] = MYAMA
    elif i == 'aeon-yamazaki18':
        it['market']['note'] = MYAMA + "受付は12/9で終了（記録用）。"
    elif i == 'itoyokado-yamazaki18':
        it['market']['note'] = ("12/15 08:00時点の大黒屋（12/14更新）：完品（箱有・ホロ有・QR有）88,000円／箱無79,000円。"
                                "買取商店92,000円（12/3更新のまま）。※受付は12/13 11:59で終了（当落12/18）。")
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
        it['market']['high'] = 15500
        it['market']['low'] = 14500
        it['netProfit'] = 8500
    elif i == 'other-20261211-edion-set1':
        it['market']['note'] = MEDION1
        it['market']['high'] = 60600
        it['market']['low'] = 55000
        it['netProfit'] = 22400
    elif i == 'other-20261211-edion-set2':
        it['market']['note'] = MEDION2
        it['market']['high'] = 65800
        it['market']['low'] = 59000
        it['netProfit'] = 27600
    elif i == 'other-20261212-futaba-terafukuoka-30th':
        it['market']['low'] = 15000
        it['market']['high'] = 16300
        it['market']['note'] = ("この店は「BOX商品はシュリンクを剥がしてお渡し」なのでシュリンクなし買取で判定。"
                                "12/15 08:00 pokeso：シュリンクなし最高16,300円（KURO・マッチョ）／トレカZ・買取北斎15,000円"
                                "（シュリンク付きなら最高19,000円）。")
        it['note'] = (it.get('note') or '') + ("／※12/15 08:00のシュリンクなし16,300円で再計算：差額+9,100円−往復交通費3,000円"
                                               "＝実質+6,100円（下限15,000円なら+4,800円）。買取発送800円を足すと+5,300／+4,000円で"
                                               "下限は5,000円基準割れ。往復約8時間。本日12/15 21:00締切。")
        it.pop('netProfit', None)
    elif i == 'other-20261214-morimachi-30th':
        it['market']['low'] = 15000
        it['market']['high'] = 16300
        it['market']['note'] = ("この店は「シュリンクを切ってお渡し」なのでシュリンクなし買取で判定。12/15 08:00 pokeso："
                                "シュリンクなし最高16,300円（KURO・マッチョ）／トレカZ・買取北斎15,000円"
                                "（シュリンク付きなら最高19,000円）。")
        it['note'] = (it.get('note') or '') + ("／※12/15 08:00のシュリンクなし16,300円でも差額+9,100円−往復燃料900円"
                                               "＝実質+8,200円（下限15,000円なら+6,900円）。買取発送800円込みで+7,400／+6,100円。")
    elif i == 'luruna-pd30-2':
        it['market']['note'] = ("12/15 08:00 pokeso（未開封・14店）：最高12,200円（買取ギルド・エノキング・ホムラ・据え置き）／"
                                "TOP OFFER・コレクターズ11,500円／中央値9,500円。"
                                "定価6,200＋送料660＋買取発送800で最高値でも実質+4,540円＝5,000円基準割れ（中央値なら+1,840円）。")
    return it


path = 'data_other.json'
data = json.load(open(path, encoding='utf-8'))
for it in data:
    upd(it)
for new in (DORASUTA, BEPPU, NAKATSU):
    if not any(x.get('id') == new['id'] for x in data):
        data.append(copy.deepcopy(new))
json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('data_other:', len(data))

h = open('index.html', encoding='utf-8').read()
dec = json.JSONDecoder()

spans = []
for m in re.finditer(r'const ITEMS = ', h):
    obj, end = dec.raw_decode(h, m.end())
    spans.append((m.end(), end, obj))
assert len(spans) == 2, len(spans)
newjson = None
for s, e, arr in spans:
    for it in arr:
        upd(it)
    for new in (DORASUTA, BEPPU, NAKATSU):
        if not any(x.get('id') == new['id'] for x in arr):
            arr.append(copy.deepcopy(new))
    j = json.dumps(arr, ensure_ascii=False)
    if newjson is None:
        newjson = j
    else:
        assert j == newjson, 'ITEMS blocks differ'
for s, e, _ in sorted(spans, key=lambda t: -t[0]):
    h = h[:s] + newjson + h[e:]

sspans = []
for m in re.finditer(r'const STORES = ', h):
    obj, end = dec.raw_decode(h, m.end())
    sspans.append((m.end(), end, obj))
assert len(sspans) == 2, len(sspans)
sjson = None
for s, e, arr in sspans:
    if not any(x.get('id') == STORES_NEW['id'] for x in arr):
        arr.append(copy.deepcopy(STORES_NEW))
    j = json.dumps(arr, ensure_ascii=False)
    if sjson is None:
        sjson = j
    else:
        assert j == sjson, 'STORES blocks differ'
for s, e, _ in sorted(sspans, key=lambda t: -t[0]):
    h = h[:s] + sjson + h[e:]

h = h.replace("DATA_AT = new Date('2026-12-14T16:00:00+09:00')", "DATA_AT = new Date('2026-12-15T08:00:00+09:00')")
h = h.replace('情報は2026-12-14 16:00時点', '情報は2026-12-15 08:00時点')
h = h.replace('<p>データ基準：<b>2026年12月14日（月）16:00 JST</b>。', '<p>データ基準：<b>2026年12月15日（火）08:00 JST</b>。')
h = h.replace('既存案件は12/14 16:00時点', '既存案件は12/15 08:00時点')

NEWK = ('<p><span class="k">基準割れ（2026/12/15 08:00時点の受付中）</span>：30thプレミアムデッキ（Luruna・ポケセン）実質+4,540円（中央値なら+1,840円）／'
        'TSUTAYA別府上人ヶ浜店のMEGAドリームex単体（シュリンクなし9,900〜10,500円で差額4,400〜5,000円−往復交通費420円＝+3,980〜+4,580円。30thと同時当選なら1往復で足りる）／'
        'ハドウシーカー Amazon招待 −800〜−100円／POTATO KING ハドウシーカー −880円・ニンジャスピナー +20円／'
        'ジョーシン MEGAドリームex（1/20締切・5,500円＋送料無料→買取11,000円）は買取発送800円を引くと+4,700円でわずかに基準割れ。<br>'
        '<span class="k">下限で基準割れ</span>：フタバ図書TERA粕屋町の30thはシュリンクなし15,000〜16,300円で実質+4,800〜+6,100円（買取発送800円込みで+4,000〜+5,300円）＝下限では基準割れ、往復約8時間・本日21:00締切。<br>'
        '30th BOXは12/15 08:00に19,000円へ+200（シュリンクなし16,300円、30日前22,500円→−15.6%）。テラスタルフェスexは16,000円→15,500円（−500）。<br>'
        '<span class="k">締切済み</span>：楽天ブックス30th（12/14 09:59終了・当選なら+10,984円）／TCG SUCH 30th（12/14 23:00終了・当選なら+10,000円）／'
        'イトーヨーカドー洋酒抽選（12/13 11:59終了。山崎18年+12,240／響21年（箱なし59,500円）−8,260円／白州18年（箱なし62,000〜65,000円）−5,760〜−2,760円）／'
        'TSUTAYA中津 ワンピST-37/38（12/13 23:59・利益幅なし）／TSUTAYA積文館シュロアモール 30th（LivePocketで12/13 21:45受付終了）／'
        'しまむら30th（12/13 23:00）／福福トレカ ブラックボルト（12/13 23:59）／ノジマ福袋No.3 PS5 Pro（12/13 23:59・当選なら実質+11.1万円）／'
        'トレカショップDANDAN 30th（12/13 23:59）。<b>どれも応募は無料</b>で、買うのは当選後だけです。</p>')
h2, n = re.subn(r'<p><span class="k">基準割れ（2026/12/14 16:00時点の受付中）</span>.*?</p>', NEWK, h, flags=re.S)
assert n == 2, n
h = h2
open('index.html', 'w', encoding='utf-8').write(h)
print('index items:', len(spans[0][2]))
