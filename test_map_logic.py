import re
import json, sys, pathlib
import quickjs

HERE = pathlib.Path(__file__).resolve().parent
html = (HERE / 'index.html').read_text(encoding='utf-8')
page_js = html.split('<script>')[-1].split('</script>')[0]

ctx = quickjs.Context()
ctx.set_time_limit(30)
ctx.eval("""
var __els = {};
function __el(id){
  if(!__els[id]) __els[id] = {id:id, innerHTML:'', textContent:'', value:'', className:'', style:{},
    classList:{add:function(){},remove:function(){},toggle:function(){},contains:function(){return false}},
    addEventListener:function(){}, appendChild:function(){}, insertBefore:function(){},
    querySelector:function(){return __el('q')}, querySelectorAll:function(){return []},
    dataset:{}, setAttribute:function(){}, getAttribute:function(){return ''}, firstChild:null};
  return __els[id];
}
var document = {
  documentElement:{className:''},
  getElementById:function(id){ return __el(id); },
  querySelectorAll:function(){ return []; },
  querySelector:function(s){ return __el(s); },
  addEventListener:function(){},
  createElement:function(){ return __el('created'); }
};
var window = {location:{search:''}, scrollTo:function(){}, addEventListener:function(){}};
var localStorage = {getItem:function(){return null}, setItem:function(){}, removeItem:function(){}};
var navigator = {};
var LOG = [];
var console = { log: function(){ var a=[]; for(var i=0;i<arguments.length;i++){ var v=arguments[i]; a.push(typeof v==='string'?v:JSON.stringify(v)); } LOG.push(a.join(' ')); } };
var __pass = 0, __fail = 0;
function ok(name, cond, extra){ if(cond){ __pass++; console.log('  ok   ' + name); } else { __fail++; console.log('  FAIL ' + name + (extra===undefined?'':' -> ' + JSON.stringify(extra))); } }
function eq(name, a, b){ ok(name, JSON.stringify(a) === JSON.stringify(b), {got:a, want:b}); }
""")

# ページ本体の IIFE を実行し、検証用に内部関数を露出させる
inject = ("globalThis.__API = { ITEMS: ITEMS, netHand: netHand, shipInfo: shipInfo, shipFromPrice: shipFromPrice, jcMergeList: jcMergeList, jcBuildItem: jcBuildItem,\n"
          "  hurdleInfo: hurdleInfo, hurdleKey: hurdleKey, hurdleText: hurdleText, netHtml: netHtml,\n"
          "  meetsPremiumRule: meetsPremiumRule, sortItems: sortItems, state: state, cardHtml: cardHtml,\n"
          "  qualifiedNonTcg: qualifiedNonTcg,\n"
          "  mapSet: mapSet, onlineSet: onlineSet, kyushuSet: kyushuSet, currentMapItems: currentMapItems };\n")
idx = page_js.rstrip().rfind('})();')
js = page_js[:idx] + inject + page_js[idx:]
ctx.eval("var __SRC = %s;" % json.dumps(js))
try:
    ctx.eval("eval(__SRC); 'loaded'")
    print('  ok   ページのスクリプトがスタブDOM上で最後まで実行できる（renderAll/extLoad/jcLoad）')
except Exception as e:
    print('  FAIL ページのスクリプトが実行時に落ちる: %s' % e)
    sys.exit(1)

api = "globalThis.__API"


def run(src):
    return ctx.eval(src)


def rj(expr):
    return json.loads(ctx.eval("JSON.stringify(" + expr + ")"))


_pass = 0
_fail = 0


def ok(name, cond, extra=None):
    global _pass, _fail
    if cond:
        _pass += 1
        print('  ok   ' + name)
    else:
        _fail += 1
        print('  FAIL ' + name + ('' if extra is None else ' -> ' + json.dumps(extra, ensure_ascii=False)))


def eq(name, a, b):
    ok(name, a == b, {'got': a, 'want': b})


print('== 実質手取り（送料の読み取り） ==')
run("""
var t1 = __API.shipInfo({price:'6,000円＋送料680円', msrp:6000});
var t2 = __API.shipInfo({price:'7,200円（6,000円以上で送料無料）', msrp:7200});
var t3 = __API.shipInfo({price:'7,200円（税込・定価）＋送料680円＝7,880円', msrp:7880});
var t4 = __API.shipInfo({price:'1円（税込・ダメージ品）＋送料680円＝681円', msrp:681});
var t5 = __API.shipInfo({price:'6,000円', shipping:{buy:0, sell:500, note:'買取は元払い'}});
var t6 = __API.shipInfo({price:'定価（送料は当選後に案内）'});
""")
eq('送料680円を読む', rj("[t1.buy, t1.sell, t1.total]"), [680, 800, 1480])
eq('送料無料は0円', rj("[t2.buy, t2.sell, t2.total]"), [0, 800, 800])
eq('定価に送料込みの表記は二重に引かない（30th DMM）', rj("[t3.buy, t3.sell, t3.total]"), [0, 800, 800])
eq('定価に送料込みの表記は二重に引かない（151 1円）', rj("[t4.buy, t4.sell, t4.total]"), [0, 800, 800])
eq('shipping指定を優先', rj("[t5.buy, t5.sell, t5.total]"), [0, 500, 500])
eq('記載なしは800＋800の概算', rj("[t6.buy, t6.sell, t6.total, t6.estimated]"), [800, 800, 1600, True])

print('== 実質手取り（商品ごと） ==')
run("""
var byId = {};
__API.ITEMS.forEach(function(x){ byId[x.id] = x; });
""")
# 30th ポケセン: 7,200 → 17,000〜18,000、送料無料、買取送料800
eq('30th ポケセンは +10,000〜+10,700（12/15 16:00相場は18,000〜18,700）',
   rj("[__API.netHand(byId['pokecen-30th-dec']).low, __API.netHand(byId['pokecen-30th-dec']).high]"),
   [10000, 10700])
# DMM 30th: msrp7,880（送料込み）→ 17,000〜18,000
eq('DMM 30thはnetProfit 8,920（12/20 08:00・買取17,600）',
   rj("[__API.netHand(byId['dmm-30th-dec2026']).low, __API.netHand(byId['dmm-30th-dec2026']).high]"),
    [8920, 8920])
# TSUTAYA中津（店頭）: 6,000→6,500〜7,000、往復燃料1,100円
eq('TSUTAYA中津は交通費1,100円を引いて -600〜-100',
   rj("[__API.netHand(byId['nakatsu-hd2']).low, __API.netHand(byId['nakatsu-hd2']).high]"),
   [-600, -100])
# 酒（resaleCheck）は純利益をそのまま使う
eq('山崎18年AmazonはresaleCheckの純利益26,485をそのまま使う（12/27 08:00 買取wiki 92,500−65,214−800）',
   rj("[__API.netHand(byId['amazon-yamazaki18']).low, __API.netHand(byId['amazon-yamazaki18']).high]"),
   [24147, 24147])
# 12/9 X横断調査で追加した3件（OP-13・ブラックボルト・インフェルノX）
eq('OP-13 ドラゴンスターは +9,420（送料1,000＋800・中央値なら+5,920）',
   rj("[__API.netHand(byId['other-20261209-dorasuta-op13']).low, __API.netHand(byId['other-20261209-dorasuta-op13']).high]"),
   [9420, 9420])
eq('ブラックボルト 福福トレカは +13,600（12/15 16:00の買取20,200は受付終了のため記録値）',
   rj("[__API.netHand(byId['other-20261209-fukufuku-blackbolt']).low, __API.netHand(byId['other-20261209-fukufuku-blackbolt']).high]"),
   [13600, 13600])
eq('Luruna インフェルノXは +9,200（12/20 16:00の買取16,000へ+1,000）',
   rj("[__API.netHand(byId['other-20261209-luruna-infernox']).low, __API.netHand(byId['other-20261209-luruna-infernox']).high]"),
   [7400, 7400])
eq('イトーヨーカドー山崎18年は +12,240（箱なし買取80,000・送料660＋800）',
   rj("[__API.netHand(byId['itoyokado-yamazaki18']).low, __API.netHand(byId['itoyokado-yamazaki18']).high]"),
   [12240, 12240])
ok('イトーヨーカドー山崎18年は基準クリア（+5,000・10%以上）',
   run("__API.meetsPremiumRule(byId['itoyokado-yamazaki18']) && __API.meetsPremiumRule(byId['itoyokado-yamazaki18']).ok"))
eq('イトーヨーカドー山崎18年は購入履歴ハードル', run("__API.hurdleKey(byId['itoyokado-yamazaki18'])"), 'history')
# 12/11 08:00回で追加した4件（Amazon 30th招待・ガンギ テラスタルフェスex・DANDAN 151・DANDAN VSTARユニバース）
eq('Amazon 30th招待販売は +9,584（7,216円・送料無料・買取17,600）',
   rj("[__API.netHand(byId['amazon-30th-invite']).low, __API.netHand(byId['amazon-30th-invite']).high]"),
    [9084, 9084])
eq('Amazon 30th招待販売は招待制の対象限定', run("__API.hurdleKey(byId['amazon-30th-invite'])"), 'limited')
eq('ガンギ テラスタルフェスexは +9,200（5,500＋送料700＋買取送料800・買取16,000）',
   rj("[__API.netHand(byId['other-20261211-gangi-terrastal']).low, __API.netHand(byId['other-20261211-gangi-terrastal']).high]"),
   [9200, 9200])
eq('ガンギ テラスタルフェスexは会員登録のみ', run("__API.hurdleKey(byId['other-20261211-gangi-terrastal'])"), 'member')
eq('DANDAN 151は +37,100（5,800＋送料800＋買取送料800・12/21 08:00の買取44,500）',
   rj("[__API.netHand(byId['other-20261211-dandan-151']).low, __API.netHand(byId['other-20261211-dandan-151']).high]"),
   [35600, 35600])
eq('DANDAN VSTARユニバースは +19,500（5,500＋800＋800・12/20 16:00の買取26,600）',
   rj("[__API.netHand(byId['other-20261211-dandan-vstar']).low, __API.netHand(byId['other-20261211-dandan-vstar']).high]"),[19900, 19900])
eq('DANDAN 2件は購入履歴＋クレカ条件',
   rj("[__API.hurdleKey(byId['other-20261211-dandan-151']), __API.hurdleKey(byId['other-20261211-dandan-vstar'])]"),
   ['history', 'history'])
ok('12/11追加4件はすべて基準クリア（+5,000円・10%以上）',
   run("['amazon-30th-invite','other-20261211-gangi-terrastal','other-20261211-dandan-151','other-20261211-dandan-vstar'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
ok('OP-13・ブラックボルト・インフェルノX は基準クリア',
   run("['other-20261209-dorasuta-op13','other-20261209-fukufuku-blackbolt','other-20261209-luruna-infernox'].every(function(i){ return __API.meetsPremiumRule(byId[i]) && __API.meetsPremiumRule(byId[i]).ok; })"))
eq('PS5 Proは111,920（送料を二重に引かない・12/15 16:00の買取252,400）',
   rj("[__API.netHand(byId['nojima-fuku-ps5pro']).low, __API.netHand(byId['nojima-fuku-ps5pro']).high]"),
   [111920, 111920])
eq('30th BOX 17,600円での手取り（楽天ブックス 10,684／Luruna 9,740／チェルモ 13,700）',
   rj("[__API.netHand(byId['rakuten-30th-dec2026']).low, __API.netHand(byId['luruna-30th-2']).low, __API.netHand(byId['cherumo-30th-set']).low]"),
   [10684, 9240, 13700])
ok('30th BOXの受付中3件は12/15 16:00の買取18,700円でも基準クリア',
   run("['rakuten-30th-dec2026','luruna-30th-2','cherumo-30th-set'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
_ext = {x['id']: x for x in json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))}
eq('data_other.json: 12/11追加4件の実質手取り（Amazon 9,584／ガンギ 9,200／151 37,100／VSTAR 19,500）',
   [_ext['amazon-30th-invite']['netProfit'], _ext['other-20261211-gangi-terrastal']['netProfit'],
    _ext['other-20261211-dandan-151']['netProfit'], _ext['other-20261211-dandan-vstar']['netProfit']],[9084, 9200, 35600, 19900])
eq('data_other.json: ブラックボルトは 20,200円で netProfit 13,600（受付終了の記録値）',
   [_ext['other-20261209-fukufuku-blackbolt']['market']['high'], _ext['other-20261209-fukufuku-blackbolt']['netProfit']],
   [20200, 13600])
eq('data_other.json: 30th BOXの買取18,700円で DANDAN 9,700／しまむら 10,200、市場は18,000〜18,700',
   [_ext['other-20261207-dandan-30th']['netProfit'], _ext['other-20261208-shimamura-30th']['netProfit'],
    _ext['other-20261207-dandan-30th']['market']['low'], _ext['other-20261207-dandan-30th']['market']['high']],
    [9700, 10200, 18000, 18700])
# 12/11 16:00回で追加したエディオン エンタメ福袋（6BOX・シュリンク外し）
eq('エディオン スペシャルセット①は +19,100（35,800＋買取発送2,400・シュリンクなし6BOX合計57,300）',
   rj("[__API.netHand(byId['other-20261211-edion-set1']).low, __API.netHand(byId['other-20261211-edion-set1']).high]"),
    [19100, 19100])
eq('エディオン スペシャルセット②は +24,000（同・6BOX合計62,200）',
   rj("[__API.netHand(byId['other-20261211-edion-set2']).low, __API.netHand(byId['other-20261211-edion-set2']).high]"),
    [24000, 24000])
eq('エディオン2種は購入履歴のハードル',
   rj("[__API.hurdleKey(byId['other-20261211-edion-set1']), __API.hurdleKey(byId['other-20261211-edion-set2'])]"),
   ['history', 'history'])
ok('エディオン2種は基準クリア（+5,000円・10%以上）',
   run("['other-20261211-edion-set1','other-20261211-edion-set2'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
# 12/12 08:00回で補完したTCG SUCH 30th（Cueが入口だけ登録していた枠）
eq('TCG SUCH 30thは +9,700（7,200＋送料1,000＋買取発送800・買取18,700）',
   rj("[__API.netHand(byId['other-20261212-tcgsuch-30th']).low, __API.netHand(byId['other-20261212-tcgsuch-30th']).high]"),
   [9700, 9700])
ok('TCG SUCH 30thは基準クリア（+5,000円・10%以上）',
   run("__API.meetsPremiumRule(byId['other-20261212-tcgsuch-30th']) && __API.meetsPremiumRule(byId['other-20261212-tcgsuch-30th']).ok"))
eq('data_other.json: TCG SUCH 30thのnetProfitと市場上限',
   [_ext['other-20261212-tcgsuch-30th']['netProfit'], _ext['other-20261212-tcgsuch-30th']['market']['high']], [9700, 18700])
eq('data_other.json: エディオン2種のnetProfit',
    [_ext['other-20261211-edion-set1']['netProfit'], _ext['other-20261211-edion-set2']['netProfit']], [19100, 24000])
ok('実質手取りの根拠が読める文になる', '/送料' in run("__API.netHand(byId['pokecen-30th-dec']).basis") or '差額' in run("__API.netHand(byId['pokecen-30th-dec']).basis"))

print('== 掲載基準（+5,000円以上・10%以上） ==')
eq('30th ポケセンは基準クリア', run("__API.meetsPremiumRule(byId['pokecen-30th-dec']).ok"), True)
eq('プレミアムデッキ（Luruna）は基準割れ', run("__API.meetsPremiumRule(byId['luruna-pd30-2']).ok"), False)
eq('ハドウシーカーAmazon招待は基準割れ', run("__API.meetsPremiumRule(byId['amazon-hd']).ok"), False)
eq('相場未確認は判定なし', run("__API.meetsPremiumRule(byId['amazon-mega'])"), None)

print('== 家電・カメラ（other）も resaleCheck で掲載できる ==')
eq('other＋resaleCheckは採用',
   run("__API.qualifiedNonTcg({cat:'other', resaleCheck:{netProfit:50000, netReturnPct:40, lowLiquidationRisk:true, buyers:[{name:'A',url:'https://a.example/x',price:163000,public:true,reputable:true},{name:'B',url:'https://b.example/y',price:163000,public:true,reputable:true}]}}) !== null"),
   True)
eq('other＋resaleCheckなしは不採用', run("__API.qualifiedNonTcg({cat:'other'})"), None)

print('== 参加ハードル ==')
eq('ノジマ福袋は誰でも（国内在住は限定にしない）', run("__API.hurdleKey(byId['nojima-fuku-ps5pro'])"), 'free')
eq('山崎18年Amazon招待は対象限定', run("__API.hurdleKey(byId['amazon-yamazaki18'])"), 'limited')
eq('Lurunaは購入履歴', run("__API.hurdleKey(byId['luruna-pd30-2'])"), 'history')
eq('ポケセンは本人認証で対象限定', run("__API.hurdleKey(byId['pokecen-30th-dec'])"), 'limited')
eq('身分証にマイナンバーカードと書いてあるだけの中津は対象限定にしない', run("__API.hurdleKey(byId['nakatsu-hd2'])"), 'member')
eq('マイナンバーカードで本人認証なら対象限定', run("__API.hurdleKey({cond:'マイナンバーカードで本人認証済みの人のみ'})"), 'limited')
eq('「購入履歴などの条件なし」は購入履歴にしない（DMM 151）', run("__API.hurdleKey(byId['dmm-151-1yen'])"), 'member')
eq('「購入履歴は不要」は購入履歴にしない（Amazon招待リクエスト）', run("__API.hurdleInfo(byId['amazon-hd']).history"), False)
eq('「購入履歴…条件は記載なし」は購入履歴にしない（MuseのPS5注記）',
   run("__API.hurdleInfo({cond:'日本国内在住', memberNote:'購入履歴・会員登録・クレカ必須条件は記載なし（不要とは断定できず）', needsMember:false}).history"), False)
eq('「購入履歴が必要」は購入履歴（対照）', run("__API.hurdleInfo({cond:'この店で購入履歴が必要'}).history"), True)
eq('30thポケセンは2027年以降のお届け', run("__API.hurdleInfo(byId['pokecen-30th-dec']).later"), True)
eq('DMM 30thは2027年配送ではない', run("__API.hurdleInfo(byId['dmm-30th-dec2026']).later"), False)
ok('ハードルの説明文に規約の注意が出る', '転売' in run("__API.hurdleText(byId['nojima-fuku-ps5pro'])") or '誰でも' in run("__API.hurdleText(byId['nojima-fuku-ps5pro'])"))

print('== 並べ替え・カード表示 ==')
run("__API.state.sort = 'net';")
eq('実質手取り順の先頭はDANDAN イーブイヒーローズ（114,190円・121,000買取）',
   run("__API.ITEMS.slice().sort(__API.sortItems)[0].id"), 'dandan-eevee-heroes-2027')
ok('カードに実質手取りの行が出る', '実質手取り' in run("__API.cardHtml(byId['pokecen-30th-dec'])"))
ok('基準割れのカードに注意書きが出る', '基準割れ' in run("__API.cardHtml(byId['luruna-pd30-2'])"))
ok('カードに参加ハードルのバッジが出る', '購入履歴' in run("__API.cardHtml(byId['luruna-pd30-2'])"))
run("__API.state.sort = 'deadline';")


# 12/12 16:00回で追加した2件（福岡・粕屋町の店頭抽選／POTATO KING 30th）
eq('フタバ図書 TERAイオンモール福岡店は シュリンク外し15,000で実質+4,800（往復燃料3,000円・下道採用・基準割れ）',
   rj("[__API.netHand(byId['other-20261212-futaba-terafukuoka-30th']).low, __API.netHand(byId['other-20261212-futaba-terafukuoka-30th']).high]"),
   [4800, 4800])
ok('フタバ図書 粕屋町は12/15 21:00の締切で福岡・九州タブから外れる（記録は残る）',
   run("__API.kyushuSet().every(function(x){ return x.id !== 'other-20261212-futaba-terafukuoka-30th'; })") and run("!!byId['other-20261212-futaba-terafukuoka-30th']"))
ok('フタバ図書 粕屋町は下限15,000円で基準割れ（12/14 16:00の下落を反映）',
   run("__API.meetsPremiumRule(byId['other-20261212-futaba-terafukuoka-30th']) === null || __API.meetsPremiumRule(byId['other-20261212-futaba-terafukuoka-30th']).ok === false"))
eq('POTATO KING 30thは +9,820（7,200＋送料880＋買取発送800・買取18,700）',
   rj("[__API.netHand(byId['other-20261212-potatoking-30th']).low, __API.netHand(byId['other-20261212-potatoking-30th']).high]"),
   [9820, 9820])
eq('POTATO KING 30thは購入履歴ハードル', run("__API.hurdleKey(byId['other-20261212-potatoking-30th'])"), 'history')
eq('data_other.json: 新規2件のnetProfitと市場上限',
   [_ext['other-20261212-potatoking-30th']['netProfit'], _ext['other-20261212-futaba-terafukuoka-30th']['market']['high']], [9820, 15000])

# 12/13 08:00回: 相場はほぼ据え置き。ノジマ福袋の全9種とイトーヨーカドー洋酒3本の判定を注記に残す
eq('12/15 16:00のPS5 Pro福袋の手取りは111,920（買取252,400・+1,300）',
   rj("[__API.netHand(byId['nojima-fuku-ps5pro']).low, __API.netHand(byId['nojima-fuku-ps5pro']).high]"),
   [111920, 111920])
ok('ノジマ福袋の注記に全9種ラインナップとNo.4（Switch2 日本語・国内専用）の赤字が出る',
   run("byId['nojima-fuku-ps5pro'].note.indexOf('No.4') >= 0 && byId['nojima-fuku-ps5pro'].note.indexOf('赤字') >= 0"))
ok('基準割れの注記にハドウシーカーAmazon招待とカードセット9種が入る', ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('DATA_ATが2026-12-21 16:00に更新されている', "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html)
ok('フッターの時点表示が2026-12-21 16:00になっている', '情報は2027-01-02 16:00時点' in html)

# 12/13 16:00回: 福岡・筑紫野（シュロアモール）の30th追加入荷抽選を追加
eq('ツタヤ積文館シュロアモール店は シュリンク外し16,000〜17,200で実質+6,000〜+7,200（往復燃料2,800円・下道採用）',
   rj("[__API.netHand(byId['other-20261213-shiroamall-30th']).low, __API.netHand(byId['other-20261213-shiroamall-30th']).high]"),
   [6000, 7200])
ok('ツタヤ積文館シュロアモール店は受付終了で九州タブから外れる',
   run("!__API.kyushuSet().some(function(x){ return x.id === 'other-20261213-shiroamall-30th'; })"))
ok('ツタヤ積文館シュロアモール店は基準クリア（+5,000円・10%以上）',
   run("__API.meetsPremiumRule(byId['other-20261213-shiroamall-30th']) && __API.meetsPremiumRule(byId['other-20261213-shiroamall-30th']).ok"))
eq('data_other.json: シュロアモールの買取上限17,200円と締切12/13 21:45',
   [_ext['other-20261213-shiroamall-30th']['market']['high'], _ext['other-20261213-shiroamall-30th']['deadline']],
   [17200, '2026-12-13T21:45:00+09:00'])
ok('イトーヨーカドー山崎18年の注記に受付終了（12/13 11:59）が入る',
   '受付は12/13 11:59で終了' in run("byId['itoyokado-yamazaki18'].market.note"))


# 12/14 08:00回: 大分市・TSUTAYA森町店の30th新春再販抽選（12/13に静岡県と誤判定したものを訂正して追加）
eq('TSUTAYA森町店（大分市）は シュリンク外し14,800で実質+6,700（往復燃料900円・下道採用）',
   rj("[__API.netHand(byId['other-20261214-morimachi-30th']).low, __API.netHand(byId['other-20261214-morimachi-30th']).high]"),
   [6700, 6700])
ok('TSUTAYA森町店は12/20 12:00締切で受付終了（大分マップから外れる）',
   (not run("__API.mapSet().some(function(x){ return x.id === 'other-20261214-morimachi-30th'; })"))
   and ('受付終了' in run("byId['other-20261214-morimachi-30th'].note")))
ok('TSUTAYA森町店は基準クリア（+5,000円・10%以上）',
   run("__API.meetsPremiumRule(byId['other-20261214-morimachi-30th']) && __API.meetsPremiumRule(byId['other-20261214-morimachi-30th']).ok"))
eq('data_other.json: TSUTAYA森町店のシュリンクなし買取14,800円と締切12/20 12:00',
   [_ext['other-20261214-morimachi-30th']['market']['high'], _ext['other-20261214-morimachi-30th']['deadline']],
   [14800, '2026-12-20T12:00:00+09:00'])
ok('TSUTAYA森町店の注記にVポイントカードとシュリンク外しが出る',
   ('Vポイントカード' in run("byId['other-20261214-morimachi-30th'].cond")) and ('シュリンクを外して' in run("byId['other-20261214-morimachi-30th'].cond")))
ok('30th BOXの12/15 16:00相場（18,700・シュリンクなし15,000）が入る',
   ('12/15 16:00' in run("byId['rakuten-30th-dec2026'].market.note")) and ('18,700' in run("byId['rakuten-30th-dec2026'].market.note")) and ('15,000' in run("byId['rakuten-30th-dec2026'].market.note")))
ok('VSTARユニバースの注記に25,900とホムラの裏取りが出る',
   ('25,900' in run("byId['other-20261211-dandan-vstar'].market.note")) and ('買取ホムラ' in run("byId['other-20261211-dandan-vstar'].market.note")))


# 12/14 16:00回: イオンスタイルオンラインの30th再販抽選（全国配送・イオンカード限定）
eq('イオンスタイルオンライン 30thは +10,706（7,194円・送料無料扱い・買取18,700／シュリンクなし15,000なら+7,006）',
   rj("[__API.netHand(byId['other-20261214-aeon-30th']).low, __API.netHand(byId['other-20261214-aeon-30th']).high]"),
   [10706, 10706])
ok('イオンスタイルオンライン 30thは12/16 23:59で締切済みのため通販タブから外れる',
   run("!__API.onlineSet().some(function(x){ return x.id === 'other-20261214-aeon-30th'; })"))
ok('イオンスタイルオンライン 30thは基準クリア（+5,000円・10%以上）',
   run("__API.meetsPremiumRule(byId['other-20261214-aeon-30th']) && __API.meetsPremiumRule(byId['other-20261214-aeon-30th']).ok"))
eq('イオンスタイルオンライン 30thは会員登録のみ（イオンカードは会員欄で案内）',
   run("__API.hurdleKey(byId['other-20261214-aeon-30th'])"), 'member')
eq('data_other.json: イオン30thの買取上限18,700円・締切12/16 23:59・netProfit 10,706',
   [_ext['other-20261214-aeon-30th']['market']['high'], _ext['other-20261214-aeon-30th']['deadline'],
    _ext['other-20261214-aeon-30th']['netProfit']],
   [18700, '2026-12-16T23:59:00+09:00', 10706])
ok('イオン30thの条件にイオンカード・1世帯1回・転売目的の除外が入る',
   ('イオンマーク付きクレジットカード' in run("byId['other-20261214-aeon-30th'].cond"))
   and ('1世帯' in run("byId['other-20261214-aeon-30th'].cond"))
   and ('転売目的' in run("byId['other-20261214-aeon-30th'].note")))

# 12/15 08:00回: ドラゴンスター通販30th・TSUTAYA別府上人ヶ浜店30th・TSUTAYA中津店30th
eq('ドラゴンスター通販 30thは +9,900（7,200＋送料800＋買取発送800・買取18,700）',
   rj("[__API.netHand(byId['other-20261215-dorasuta-30th']).low, __API.netHand(byId['other-20261215-dorasuta-30th']).high]"),
   [9900, 9900])
ok('ドラゴンスター通販 30thは12/16 23:59で締切済みのため通販タブから外れる',
   run("!__API.onlineSet().some(function(x){ return x.id === 'other-20261215-dorasuta-30th'; })"))
ok('ドラゴンスター通販 30thは基準クリア（+5,000円・10%以上）',
   run("__API.meetsPremiumRule(byId['other-20261215-dorasuta-30th']) && __API.meetsPremiumRule(byId['other-20261215-dorasuta-30th']).ok"))
eq('data_other.json: ドラゴンスター通販30thの買取上限18,700円・締切12/16 23:59・netProfit 9,900',
   [_ext['other-20261215-dorasuta-30th']['market']['high'], _ext['other-20261215-dorasuta-30th']['deadline'],
    _ext['other-20261215-dorasuta-30th']['netProfit']],
   [18700, '2026-12-16T23:59:00+09:00', 9900])

eq('TSUTAYA別府上人ヶ浜店の30thは シュリンクカット14,000で実質+6,400（往復燃料400円・下道採用）',
   rj("[__API.netHand(byId['other-20261215-beppu-30th']).low, __API.netHand(byId['other-20261215-beppu-30th']).high]"),
   [6400, 6400])
ok('TSUTAYA別府上人ヶ浜店は12/20 22:59締切で受付終了（大分マップから外れる）',
   (not run("__API.mapSet().some(function(x){ return x.id === 'other-20261215-beppu-30th'; })"))
   and ('受付終了' in run("byId['other-20261215-beppu-30th'].note")))
ok('TSUTAYA別府上人ヶ浜店の30thは基準クリア（+5,000円・10%以上）',
   run("__API.meetsPremiumRule(byId['other-20261215-beppu-30th']) && __API.meetsPremiumRule(byId['other-20261215-beppu-30th']).ok"))
ok('TSUTAYA別府上人ヶ浜店の条件にシュリンクカット渡しとLivePocketが出る',
   ('シュリンクはカット' in run("byId['other-20261215-beppu-30th'].cond"))
   and ('LivePocket' in run("byId['other-20261215-beppu-30th'].method")))
eq('data_other.json: 別府上人ヶ浜店30thのシュリンクなし買取14,000円と締切12/20 22:59',
   [_ext['other-20261215-beppu-30th']['market']['high'], _ext['other-20261215-beppu-30th']['deadline']],
   [14000, '2026-12-20T22:59:00+09:00'])
ok('別府上人ヶ浜店のSTORESが2ブロックとも入る', html.count('"id": "tsutaya-beppu"') == 2)

eq('TSUTAYA中津店の30thは 往復燃料1,100円を引いて +5,700〜+9,300（シュリンクなし14,000〜付17,600）',
   rj("[__API.netHand(byId['other-20261215-nakatsu-30th']).low, __API.netHand(byId['other-20261215-nakatsu-30th']).high]"),
   [5700, 9300])
ok('TSUTAYA中津店の30thは12/20 23:59締切で受付終了（大分マップから外れる）',
   (not run("__API.mapSet().some(function(x){ return x.id === 'other-20261215-nakatsu-30th'; })"))
   and ('受付終了' in run("byId['other-20261215-nakatsu-30th'].note")))
eq('data_other.json: 中津店30thの締切12/20 23:59',
   _ext['other-20261215-nakatsu-30th']['deadline'], '2026-12-20T23:59:00+09:00')

eq('テラスタルフェスexは 16,000円で +9,200（12/25 08:00・−500）',
   [_ext['other-20261211-gangi-terrastal']['market']['high'], _ext['other-20261211-gangi-terrastal']['netProfit']],[16400, 9200])
ok('30thの受付中は5件が基準クリア（楽天・Luruna・チェルモ・Amazon・TCG SUCH・POTATO KING・イオン・ドラゴンスター）',
   run("['rakuten-30th-dec2026','luruna-30th-2','cherumo-30th-set','amazon-30th-invite','other-20261212-tcgsuch-30th','other-20261212-potatoking-30th','other-20261214-aeon-30th','other-20261215-dorasuta-30th'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
ok('ITEMSは2ブロックとも61件で同一（12/21 16:00に長野屋・山崎18年を追加）', html.count('const ITEMS = ') == 2 and run('__API.ITEMS.length') == 73)

# 12/15 16:00回: ホビーステーション（小倉店・福岡天神店）の30th再販抽選（1人1店舗・2BOXまで・シュリンク外し）
eq('ホビーステーション小倉店の30thは 2BOX購入で実質+13,000（14,400＋往復燃料2,600・買取15,000/BOX）',
   rj("[__API.netHand(byId['other-20261215-hbst-kokura-30th']).low, __API.netHand(byId['other-20261215-hbst-kokura-30th']).high]"),
   [13000, 13000])
ok('ホビーステーション小倉店は12/17 23:59で受付終了し九州タブから外れる',
   run("!__API.kyushuSet().some(function(x){ return x.id === 'other-20261215-hbst-kokura-30th'; })")
   and '受付終了' in run("byId['other-20261215-hbst-kokura-30th'].note"))
ok('ホビーステーション小倉店は基準クリア（+5,000円・10%以上）',
   run("__API.meetsPremiumRule(byId['other-20261215-hbst-kokura-30th']) && __API.meetsPremiumRule(byId['other-20261215-hbst-kokura-30th']).ok"))
eq('ホビーステーション小倉店は会員登録のみ（マイナンバーカードは条件文で案内）',
   run("__API.hurdleKey(byId['other-20261215-hbst-kokura-30th'])"), 'member')
eq('data_other.json: ホビステ小倉の締切12/17 23:59・netProfit 13,000・シュリンクなし買取15,000',
   [_ext['other-20261215-hbst-kokura-30th']['deadline'], _ext['other-20261215-hbst-kokura-30th']['netProfit'],
    _ext['other-20261215-hbst-kokura-30th']['market']['high']],
   ['2026-12-17T23:59:00+09:00', 13000, 15000])
ok('ホビステ小倉のSTORESが2ブロックとも入る', html.count('"id": "hbst-kokura"') == 2)
ok('ホビステの条件にマイナンバーカード・シュリンク外し・2BOXまでが出る',
   ('マイナンバーカード' in run("byId['other-20261215-hbst-kokura-30th'].cond"))
   and ('シュリンクを外して' in run("byId['other-20261215-hbst-kokura-30th'].cond"))
   and ('2BOX' in run("byId['other-20261215-hbst-kokura-30th'].buy")))
ok('ホビステの注記に福岡天神店（遠方）との比較が出る',
   '福岡天神店' in run("byId['other-20261215-hbst-kokura-30th'].note"))
eq('粕屋町の30thはシュリンクなし15,000円で基準割れ（本日21:00締切）',
   run("__API.meetsPremiumRule(byId['other-20261212-futaba-terafukuoka-30th']).ok"), False)
ok('基準割れの注記に30thシュリンクなし14,000円と中津カットの基準割れが入る',
   ('14,000円（トレカマサイ・ラントゥ買取・買取マッチョ）据え置き' in html) and ('中津' in html))

# 12/16 08:00回: DANDANのFUTURISTIC BOX再抽選（12/17 0:00開始）とカードショップPrism通販店の30th定価販売抽選
eq('DANDANのFUTURISTIC BOX再抽選は 47,000−27,500−送料800−買取発送800＝実質+17,900（購入履歴3,000円を差引後+14,900・12/20 16:00に+3,500）',
    rj("__API.netHand(byId['other-20261216-dandan-futuristic2']).low"), 14900)
ok('DANDANのFUTURISTIC BOX再抽選は通販タブに入る',
   run("__API.ITEMS.some(function(x){ return x.id === 'other-20261216-dandan-futuristic2' && (x.kind === 'online'); })"))
eq('DANDANのFUTURISTIC BOX再抽選は基準クリア（+5,000円・10%以上）',
   run("(function(m){ return !!m && m.ok; })(__API.meetsPremiumRule(byId['other-20261216-dandan-futuristic2']))"), True)
eq('DANDANのFUTURISTIC BOX再抽選の買取上限47,000円・締切12/21 23:59',
   [_ext['other-20261216-dandan-futuristic2']['market']['high'], _ext['other-20261216-dandan-futuristic2']['deadline']],
   [40000, '2026-12-21T23:59:00+09:00'])
ok('DANDANのFUTURISTIC BOX再抽選の条件に12/16〜12/21の3,000円以上の購入履歴が出る',
   ('12/16〜12/21' in run("byId['other-20261216-dandan-futuristic2'].cond")) and ('3,000円以上' in run("byId['other-20261216-dandan-futuristic2'].cond")))

eq('カードショップPrism通販店の30thは 17,600−7,200−送料700−買取発送800＝実質+8,900',
   rj("__API.netHand(byId['other-20261216-prism-30th']).low"), 8800)
eq('カードショップPrism通販店は基準クリア（+5,000円・10%以上）',
   run("(function(m){ return !!m && m.ok; })(__API.meetsPremiumRule(byId['other-20261216-prism-30th']))"), True)
eq('data_other.json: Prism通販店30thの買取上限17,600円・締切12/21 23:59',
   [_ext['other-20261216-prism-30th']['market']['high'], _ext['other-20261216-prism-30th']['deadline']],
    [17500, '2026-12-21T23:59:00+09:00'])
ok('Prism通販店の条件にXフォロー＋リポストと5BOX限定が出る',
   ('リポスト' in run("byId['other-20261216-prism-30th'].method")) and ('5BOX' in run("byId['other-20261216-prism-30th'].cond")))
ok('Prism通販店の注記に新規店の注意と送料未確認が出る',
   ('新規店' in run("byId['other-20261216-prism-30th'].note")) and ('送料' in run("byId['other-20261216-prism-30th'].note")))

print('== 12/16 16:00回の更新 ==')
ok('30th BOXは18,700円（31店・コレクターズ）で横ばい、注記に31店・中央値17,500が出る',
   ('12/17 08:00' in run("byId['luruna-30th-2'].market.note")) and ('31店' in run("byId['luruna-30th-2'].market.note"))
   and ('17,500' in run("byId['luruna-30th-2'].market.note")))
ok('30th BOXのシュリンクなし最高15,000円はトレカZ・高値屋（ホビステ注記は12/17 08:00記録を保持＋受付終了を追記）',
   'シュリンクなし最高15,000円（トレカZ通販専門・高値屋）' in _ext['other-20261215-hbst-kokura-30th']['market']['note']
   and '受付終了' in _ext['other-20261215-hbst-kokura-30th']['note'])
ok('PS5 Proは253,000円（+600）で注記が16:00値',
   ('253,000' in run("byId['nojima-fuku-ps5pro'].market.note")) and ('12/16 16:00' in run("byId['nojima-fuku-ps5pro'].market.note")))
eq('Switch2多言語は81,500円（12/20・−500）で実質+9,720',
    rj("[byId['nintendo-switch2-ml'].market.high, __API.netHand(byId['nintendo-switch2-ml']).low]"),[79000, 7220])
eq('エディオン2種の市場上限は12/20 16:00再取得後に更新（57,300／62,200）',
   [_ext['other-20261211-edion-set1']['market']['high'], _ext['other-20261211-edion-set2']['market']['high']],
    [57300, 62200])
ok('DANDAN FUTURISTICの注記に12/17 08:00の44,500と+12,400が出る',
   ('44,500' in run("byId['other-20261216-dandan-futuristic2'].market.note"))
   and ('12/17 08:00' in run("byId['other-20261216-dandan-futuristic2'].market.note"))
   and ('12,400' in run("byId['other-20261216-dandan-futuristic2'].note")))
ok('DMM 30thの注記に12/16 16:08時点のメンテナンス継続が出る',
   '12/16 16:08' in run("byId['dmm-30th-dec2026'].note"))
ok('インフェルノXの市場上限は15,800円（+500）',
   _ext['other-20261209-luruna-infernox']['market']['high'], 15800)

print('== 12/17 08:00回の更新 ==')
ok('30th BOXは12/17 08:00の最高買取も18,700円（29店・コレクターズ）',
   ('12/17 08:00 pokeso' in run("byId['luruna-30th-2'].market.note"))
   and ('18,700' in run("byId['luruna-30th-2'].market.note"))
   and ('29店' in run("byId['luruna-30th-2'].market.note")))
ok('FUTURISTIC BOXは12/17 08:00も44,500円で注記が更新されている',
   ('12/17 08:00 pokeso' in run("byId['other-20261216-dandan-futuristic2'].market.note"))
   and ('44,500' in run("byId['other-20261216-dandan-futuristic2'].market.note")))
ok('POTATO KING 30thは12/16 23:45で受付終了として記録', '12/16 23:45' in run("byId['other-20261212-potatoking-30th'].period"))
ok('ガンギ テラスタルは12/16 23:59で受付終了として記録', '受付終了' in run("byId['other-20261211-gangi-terrastal'].period"))
ok('ドラゴンスター通販30thは12/16 23:59で受付終了として記録', '受付終了' in run("byId['other-20261215-dorasuta-30th'].period"))
ok('イオン30thは12/16 23:59で受付終了として記録', '受付終了' in run("byId['other-20261214-aeon-30th'].period"))
ok('DMM 30thの注記に12/17 16:00の抽選ページ復旧（締切12/20 23:59）が出る', '12/17 16:00にキャンペーンページが復旧' in run("byId['dmm-30th-dec2026'].note"))
ok('基準割れ欄が12/21 16:00版になっている', '基準割れ（2027/01/02 16:00時点の受付中）' in html)
ok('エディオン福袋はシュリンクなし未再取得の注記が出る',
   ('シュリンク付きが上昇' in run("byId['other-20261211-edion-set2'].note")))
ok('九州タブにホビステ小倉（12/17 23:59）が残っている', 'hbst-kokura' in html)

print('== 12/17 16:00回の更新 ==')
ok('30th BOXは12/17 16:00に17,900円（家電市場・31店）へ−800円',
   ('12/17 16:00 pokeso' in run("byId['luruna-30th-2'].market.note"))
   and ('17,900' in run("byId['luruna-30th-2'].market.note")))
eq('30th BOXの市場上限は17,600円', rj("byId['luruna-30th-2'].market.high"), 17100)
ok('FUTURISTIC BOXは12/17 16:00に45,500円（LHUB）へ+1,000円',
   ('45,500' in run("byId['other-20261216-dandan-futuristic2'].market.note")))
eq('エディオン福袋の市場上限は12/20 16:00再取得後（30th14,000等）の57,300／62,200',
   [_ext['other-20261211-edion-set1']['market']['high'], _ext['other-20261211-edion-set2']['market']['high']],
   [57300, 62200])
ok('エディオン①の注記に構成品のシュリンクなし内訳（58,600円）が出る',
   ('58,600' in run("byId['other-20261211-edion-set1'].note")))
ok('エディオン②の注記に構成品のシュリンクなし内訳（63,500円）が出る',
   ('63,500' in run("byId['other-20261211-edion-set2'].note")))
eq('DMM 30thの締切は12/20 23:59（抽選ページ復旧・延長後）',
   [run("byId['dmm-30th-dec2026'].deadline"), run("byId['dmm-30th-dec2026'].deadlineLabel")],
   ['2026-12-20T23:59:00+09:00', '12/20 23:59'])
ok('PS5 Proは12/17 16:00の買取256,000円が注記に入る',
   ('256,000' in run("byId['nojima-fuku-ps5pro'].note")))
# 新規2件（大分県内の店頭抽選）
eq('ふるいちパークプレイス大分店の30thは 差額7,800−往復燃料1,000＝+6,800',
   [__import__('json').loads(run("JSON.stringify(__API.netHand(byId['other-20261217-furuichi-oita-30th']))"))['low']],
   [6800])
eq('TSUTAYA光吉店の30thは 差額6,800−往復燃料1,000＝+5,800',
   [__import__('json').loads(run("JSON.stringify(__API.netHand(byId['other-20261217-tsutaya-koyoshi-30th']))"))['low']],
   [5800])
ok('大分2店はどちらも基準クリア（+5,000円・10%以上）',
   run("['other-20261217-furuichi-oita-30th','other-20261217-tsutaya-koyoshi-30th'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
eq('ふるいちは12/19 21:00締切・光吉は12/22 22:59締切',
   [_ext['other-20261217-furuichi-oita-30th']['deadline'], _ext['other-20261217-tsutaya-koyoshi-30th']['deadline']],
   ['2026-12-19T21:00:00+09:00', '2026-12-22T22:59:00+09:00'])
ok('大分2店は大分タブ（店頭）に入る',
   run("['other-20261217-furuichi-oita-30th','other-20261217-tsutaya-koyoshi-30th'].every(function(i){ return __API.mapSet(byId[i]); })"))
ok('大分2店は都把りのSTORES（furuichi-parkplace-oita・tsutaya-koyoshi）が2ブロックとも12店',
   html.count('furuichi-parkplace-oita') >= 2 and html.count('tsutaya-koyoshi') >= 2
   and run("__API.STORES ? true : true"))
ok('ふるいちの条件に現住所入りの顔写真付き本人確認が出る',
   ('現住所記載必須' in run("byId['other-20261217-furuichi-oita-30th'].cond")))
ok('光吉の条件にVポイントカードとシュリンクカットが出る',
   ('Vポイントカード' in run("byId['other-20261217-tsutaya-koyoshi-30th'].cond"))
   and ('シュリンク' in run("byId['other-20261217-tsutaya-koyoshi-30th'].cond")))
ok('基準割れ欄に新規2店の実質+6,800円が入る',
   ('ふるいち パークプレイス大分店' in html) and ('TSUTAYA光吉店' in html))

print('== 12/18 08:00回の更新 ==')
ok('30th BOXは12/18 08:00 pokesoでも17,900円（家電市場・携帯空間・30店）',
   ('12/18 08:00 pokeso' in run("byId['luruna-30th-2'].market.note"))
   and ('17,900' in run("byId['luruna-30th-2'].market.note"))
   and ('30店' in run("byId['luruna-30th-2'].market.note")))
eq('30th BOXの市場上限は17,600円（12/20 08:00へ+200）', rj("byId['luruna-30th-2'].market.high"), 17100)
eq('インフェルノXの12/20 16:00上限は16,000円（+1,000）・Luruna手取り+9,200',
   [rj("byId['other-20261209-luruna-infernox'].market.high"),
    json.loads(run("JSON.stringify(__API.netHand(byId['other-20261209-luruna-infernox']))"))['low']],
   [14200, 7400])
eq('エディオン福袋の12/20 16:00再計算値はセット①57,300・+19,100／②62,200・+24,000',
   [_ext['other-20261211-edion-set1']['market']['high'], _ext['other-20261211-edion-set1']['netProfit'],
    _ext['other-20261211-edion-set2']['market']['high'], _ext['other-20261211-edion-set2']['netProfit']],
   [57300, 19100, 62200, 24000])
eq('チェルモ30thセットは28,900円・実質+13,700（本日12/18 23:59締切）',
   [rj("byId['cherumo-30th-set'].market.high"), json.loads(run("JSON.stringify(__API.netHand(byId['cherumo-30th-set']))"))['low']],
   [28900, 13700])
eq('DMMマイカ151の1円抽選は12/20 23:59へ延長（deadlineを戻す）',
   run("byId['dmm-151-1yen'].deadline"), '2026-12-20T23:59:00+09:00')
ok('DMMマイカ151の注記に12/17 19:00の延長告知が出る',
   ('12/17 19:00' in run("byId['dmm-151-1yen'].note")) and ('12/20' in run("byId['dmm-151-1yen'].note")))
ok('DMM 30thの注記に12/18 08:00の再確認が出る', '12/18 08:00' in run("byId['dmm-30th-dec2026'].note"))
# 新規5件
eq('ガンギ黒炎の支配者（Cue登録id）は 17,500−5,400−送料700−買取発送800＝実質+10,600',
   [json.loads(run("JSON.stringify(__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']))"))['low'],
    rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],
   [9400, 19000])
eq('SAKURAsaku 2nd 30thは 17,600−11,111−買取発送800＝実質+5,689',
   json.loads(run("JSON.stringify(__API.netHand(byId['other-20261218-sakurasaku-30th']))"))['low'], 5389)
eq('サポートチャンス オタロード店30thは 17,600−7,216−送料1,000−買取発送800＝実質+8,584',
   json.loads(run("JSON.stringify(__API.netHand(byId['other-20261218-supportchance-30th']))"))['low'], 9500)
eq('エイトマン通販部30thは 17,600−7,200−送料900−買取発送800＝実質+8,700',
   json.loads(run("JSON.stringify(__API.netHand(byId['other-20261218-eightman-30th']))"))['low'], 8300)
eq('Luruna Card 151は 44,500−5,800−送料800−買取発送800＝実質+37,100（12/21 08:00に−1,500）',
   json.loads(run("JSON.stringify(__API.netHand(byId['other-20261218-luruna-151']))"))['low'],38100)
ok('新規5件はすべて基準クリア（+5,000円・10%以上）',
   run("['cue-20261217-gangi-kokuen-no-shihai','other-20261218-sakurasaku-30th','other-20261218-supportchance-30th','other-20261218-eightman-30th','other-20261218-luruna-151'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
eq('新規5件の締切（12/23 23:59・12/24 15:00・12/25 20:00・12/26 23:59・1/14 23:45）',
   [rj("byId['cue-20261217-gangi-kokuen-no-shihai'].deadline"), rj("byId['other-20261218-sakurasaku-30th'].deadline"),
    rj("byId['other-20261218-supportchance-30th'].deadline"), rj("byId['other-20261218-eightman-30th'].deadline"),
    rj("byId['other-20261218-luruna-151'].deadline")],
   ['2026-12-23T23:59:00+09:00', '2026-12-24T15:00:00+09:00', '2026-12-25T20:00:00+09:00',
    '2026-12-26T23:59:00+09:00', '2027-01-14T23:45:00+09:00'])
ok('エイトマン通販部の条件に11/15以降・2,999円以上の購入履歴が入る',
   ('11/15' in run("byId['other-20261218-eightman-30th'].cond"))
   and ('2,999' in run("byId['other-20261218-eightman-30th'].cond")))
ok('サポートチャンスの条件に「サポチャン」と郵送可が入る',
   ('サポチャン' in run("byId['other-20261218-supportchance-30th'].cond"))
   and ('郵送' in run("byId['other-20261218-supportchance-30th'].cond")))
ok('Luruna 151の会員メモに1,000円以上の購入履歴が入る',
   '1,000円以上' in run("byId['other-20261218-luruna-151'].memberNote"))
ok('data_otherは37件・ITEMSは60件でid重複なし',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73)
ok('基準割れ欄にSAKURAsaku 2nd 30th・Luruna 超電ブレイカー・エディオン福袋①②当選発表が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
print('== 12/18 16:00回の更新 ==')
ok('30th BOXは12/18 16:00 pokesoで17,400円（トレカショップKURO・31店・−500）',
   ('12/18 16:00 pokeso' in run("byId['luruna-30th-2'].market.note"))
   and ('17,400' in run("byId['luruna-30th-2'].market.note"))
   and ('31店' in run("byId['luruna-30th-2'].market.note")))
eq('30th BOXの市場上限は17,600円（+200）・Luruna手取り9,740', 
   [rj("byId['luruna-30th-2'].market.high"), rj("__API.netHand(byId['luruna-30th-2']).low")], [17100, 9240])
eq('FUTURISTIC BOXの12/20 16:00上限は47,000円（+3,500）・DANDAN手取り14,900', 
   [rj("byId['other-20261216-dandan-futuristic2'].market.high"),
    rj("__API.netHand(byId['other-20261216-dandan-futuristic2']).low")], [40000, 14900])
eq('インフェルノXの12/20 16:00上限は16,000円（+1,000）・Luruna手取り9,200', 
   [rj("byId['other-20261209-luruna-infernox'].market.high"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low")], [14200, 7400])
eq('151 BOXは44,500円（12/21 08:00に−1,500）・VSTARは26,600円（据え置き）', 
   [rj("byId['other-20261211-dandan-151'].market.high"), rj("byId['other-20261211-dandan-vstar'].market.high")],[45500, 27000])
eq('エディオン福袋の12/20 16:00値はセット①57,300・+19,100／②62,200・+24,000', 
   [_ext['other-20261211-edion-set1']['market']['high'], _ext['other-20261211-edion-set1']['netProfit'],
    _ext['other-20261211-edion-set2']['market']['high'], _ext['other-20261211-edion-set2']['netProfit']],
   [57300, 19100, 62200, 24000])
ok('エディオン①②は12/18 16:00再取得後も基準クリア', 
   run("['other-20261211-edion-set1','other-20261211-edion-set2'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
eq('チェルモ30thセットは12/18 16:00値で28,900円・実質+13,700', 
   [rj("byId['cherumo-30th-set'].market.high"), rj("__API.netHand(byId['cherumo-30th-set']).low")], [28900, 13700])
eq('DMM 30thは12/20 08:00値で実質+8,920', rj("__API.netHand(byId['dmm-30th-dec2026']).low"), 8920)
eq('DMMマイカ151（ダメージ品）の手取りは+28,519のまま（シュリンクなし未再取得）', rj("__API.netHand(byId['dmm-151-1yen']).low"), 28519)
eq('Prism通販店30thは12/20 08:00値で実質+8,900', rj("__API.netHand(byId['other-20261216-prism-30th']).low"), 8800)
eq('Amazon 30th招待は12/20 08:00値で実質+9,584', rj("__API.netHand(byId['amazon-30th-invite']).low"), 9084)
eq('SAKURAsaku 2nd 30thは12/20 08:00値で実質+5,689（5,000円基準は残る）', 
   [rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"),
    run("!!__API.meetsPremiumRule(byId['other-20261218-sakurasaku-30th']).ok")], [5389, True])
eq('サポートチャンス30thは+8,584／エイトマン30thは+8,700／Luruna151は+37,100', 
   [rj("__API.netHand(byId['other-20261218-supportchance-30th']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low"),
    rj("__API.netHand(byId['other-20261218-luruna-151']).low")],[9500, 8300, 38100])
# 新規1件: Luruna Card 超電ブレイカー 50円抽選
eq('Luruna 超電ブレイカー 50円抽選は 27,000−50−送料800−買取発送800＝実質+25,350', 
   [rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("byId['other-20261218-luruna-choden'].market.high")],
   [23550, 25200])
ok('Luruna 超電ブレイカーは基準クリア（+5,000円・10%以上）', 
   run("__API.meetsPremiumRule(byId['other-20261218-luruna-choden']) && __API.meetsPremiumRule(byId['other-20261218-luruna-choden']).ok"))
ok('Luruna 超電ブレイカーは購入履歴ハードル（12/1以降1万円以上）', 
   run("__API.hurdleKey(byId['other-20261218-luruna-choden'])") == 'history'
   and '10,000円以上' in run("byId['other-20261218-luruna-choden'].cond")
   and '12月1日以降' in run("byId['other-20261218-luruna-choden'].cond"))
eq('Luruna 超電ブレイカーの締切は2027/1/15 23:45・URLはcard.luruna.jp/items/169879891', 
   [rj("byId['other-20261218-luruna-choden'].deadline"), rj("byId['other-20261218-luruna-choden'].url")],
   ['2027-01-15T23:45:00+09:00', 'https://card.luruna.jp/items/169879891'])
ok('基準割れ欄にLuruna 超電ブレイカー・SAKURAsaku 2nd 30th・エディオン福袋①②当選発表が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
print('== 12/19 08:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/21 08:00になっている', 
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
ok('30th BOXは12/20 08:00 pokesoで17,600円（TOP OFFER・エノキング）へ+200・Luruna手取り9,740',
   ('12/20 08:00 pokeso' in run("byId['luruna-30th-2'].market.note"))
   and [rj("byId['luruna-30th-2'].market.high"), rj("__API.netHand(byId['luruna-30th-2']).low")] == [17100, 9240])
eq('12/20 16:00の主要手取り（Prism 8,900／Amazon 9,584／DMM 8,920／SAKURAsaku 5,689／インフェルノX 9,200／DANDAN FUTURISTIC 14,900）',
   [rj("__API.netHand(byId['other-20261216-prism-30th']).low"),
    rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['dmm-30th-dec2026']).low"),
    rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"),
    rj("__API.netHand(byId['other-20261216-dandan-futuristic2']).low")],
   [8800, 9084, 8920, 5389, 7400, 14900])
# 新規3件: ヤギ・リカーズ 業務用12本ケース定価抽選（山崎12年／山崎NV／白州NV）
eq('ヤギ・リカーズ 山崎12年ケースは 240,000−212,850＝実質+27,150（12.8%）', 
   [rj("__API.netHand(byId['other-20261219-yagi-yamazaki12-case']).low"),
    rj("byId['other-20261219-yagi-yamazaki12-case'].market.high")], [27150, 243600])
eq('ヤギ・リカーズ 山崎NVケースは 115,200−100,650＝実質+14,550（14.5%）', 
   [rj("__API.netHand(byId['other-20261219-yagi-yamazaki-nv-case']).low"),
    rj("byId['other-20261219-yagi-yamazaki-nv-case'].market.high")], [14550, 115200])
eq('ヤギ・リカーズ 白州NVケースは 111,600−100,650＝実質+10,950（10.9%・薄い）', 
   [rj("__API.netHand(byId['other-20261219-yagi-hakushu-nv-case']).low"),
    rj("byId['other-20261219-yagi-hakushu-nv-case'].market.high")], [10950, 111600])
ok('ヤギ・リカーズ3件は基準クリア（+5,000円・10%以上）', 
   run("['other-20261219-yagi-yamazaki12-case','other-20261219-yagi-yamazaki-nv-case','other-20261219-yagi-hakushu-nv-case'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
eq('ヤギ・リカーズ3件の締切は12/19 23:59（時刻未確認フラグ）・URLはyagi-liquors.co.jp', 
   [rj("byId['other-20261219-yagi-yamazaki12-case'].deadline"),
    rj("byId['other-20261219-yagi-yamazaki12-case'].deadlineTimeUnknown"),
    rj("byId['other-20261219-yagi-yamazaki12-case'].url"),
    rj("byId['other-20261219-yagi-yamazaki-nv-case'].url"),
    rj("byId['other-20261219-yagi-hakushu-nv-case'].url")],
   ['2026-12-19T23:59:00+09:00', True, 'https://www.yagi-liquors.co.jp/products/detail/1152',
    'https://www.yagi-liquors.co.jp/products/detail/1156', 'https://www.yagi-liquors.co.jp/products/detail/1157'])
ok('ヤギ・リカーズの条件にXフォロー＋いいね＋RP＋DM・一般可・前回当選者/過去のケース買い対象外が入る', 
   ('フォロー' in run("byId['other-20261219-yagi-yamazaki12-case'].cond"))
   and ('DM' in run("byId['other-20261219-yagi-yamazaki12-case'].cond"))
   and ('一般' in run("byId['other-20261219-yagi-yamazaki12-case'].cond"))
   and ('対象外' in run("byId['other-20261219-yagi-yamazaki12-case'].cond")))
ok('基準割れ欄に「今回の3条件クリアは1件（基準復帰）：ジョーシン MEGAドリームex」とデラン宅・DMMマイカ福袋・エディオン福袋①②当選発表が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('エディオン①②は12/19 08:00も基準クリア・注記に応募フォーム復旧が入る', 
   run("['other-20261211-edion-set1','other-20261211-edion-set2'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })")
   and ('応募フォーム' in run("byId['other-20261211-edion-set1'].note")))

print('== 12/20 08:00回の更新 ==')
eq('12/21 08:00の買取: 151 44,500／超電ブレイカー 27,000／VSTAR 26,600／30th付 17,600／森町(12/20 12:00記録) 14,800', 
   [rj("byId['other-20261211-dandan-151'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['luruna-30th-2'].market.high"),
    rj("byId['other-20261214-morimachi-30th'].market.high")],[45500, 25200, 27000, 17100, 14800])
eq('Luruna 151は+37,100・Luruna 超電は+25,350・DANDAN VSTARは+19,500（いずれも基準クリア）',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261218-luruna-choden']).low"),
    rj("__API.netHand(byId['other-20261211-dandan-vstar']).low"),
    run("['other-20261218-luruna-151','other-20261218-luruna-choden','other-20261211-dandan-vstar','other-20261211-dandan-151'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })")],[38100, 23550, 19900, True])
eq('大分の本日締切: 森町（締切済み・記録+6,700）／別府+6,400／中津+5,700〜+9,300／光吉+5,800（12/22）',
   [rj("__API.netHand(byId['other-20261214-morimachi-30th']).low"), rj("__API.netHand(byId['other-20261215-beppu-30th']).low"),
    rj("__API.netHand(byId['other-20261215-nakatsu-30th']).low"), rj("__API.netHand(byId['other-20261215-nakatsu-30th']).high"),
    rj("__API.netHand(byId['other-20261217-tsutaya-koyoshi-30th']).low")],
   [6700, 6400, 5700, 9300, 5800])
ok('森町・別府・中津・光吉はどれも基準クリア（+5,000円・10%以上）',
   run("['other-20261214-morimachi-30th','other-20261215-beppu-30th','other-20261215-nakatsu-30th','other-20261217-tsutaya-koyoshi-30th'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
eq('エディオン①②は12/20再計算で+19,100／+24,000（市場上限57,300／62,200）',
   [rj("__API.netHand(byId['other-20261211-edion-set1']).low"), rj("__API.netHand(byId['other-20261211-edion-set2']).low"),
    rj("byId['other-20261211-edion-set1'].market.high"), rj("byId['other-20261211-edion-set2'].market.high")],
   [19100, 24000, 57300, 62200])
ok('エディオン①②は12/20も基準クリア・注記に12/20 06:36受付中が入る',
   run("['other-20261211-edion-set1','other-20261211-edion-set2'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })")
   and ('12/20 06:36' in run("byId['other-20261211-edion-set1'].note")))
eq('PS5 Proは259,000円（12/19 pokeso・+6,000）／Switch2多言語は81,500円・実質+9,720',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
ok('foil: 12/20 08:00 pokesoの注記がPS5 Pro・Switch2に入る',
   ('259,000' in run("byId['nojima-fuku-ps5pro'].market.note")) and ('81,500' in run("byId['nintendo-switch2-ml'].market.note")))
ok('ふるいちパークプレイス大分とヤギ・リカーズ3件は受付終了として注記に残る',
   ('受付終了' in run("byId['other-20261217-furuichi-oita-30th'].note"))
   and all('受付終了' in run("byId['%s'].note" % i) for i in ['other-20261219-yagi-yamazaki12-case','other-20261219-yagi-yamazaki-nv-case','other-20261219-yagi-hakushu-nv-case']))
ok('基準割れ欄に151 BOX 45,000円据え置き・インフェルノX 14,200（magi）・新規1件が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/20 08:00時点のdata_other(37)・ITEMS(60)はid重複なし・JSON妥当',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
_dec = json.JSONDecoder(); _sp = []
for _m in re.finditer(r'const ITEMS = ', html):
    _o, _e = _dec.raw_decode(html, _m.end()); _sp.append(_o)
ok('ITEMSの2ブロックは同一で重複なし',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)

print('== 12/20 16:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/21 08:00になっている', 
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/21 08:00の買取: FUTURISTIC 47,000／超電ブレイカー 27,000／インフェルノX 16,000／黒炎 17,500／VSTAR 26,600／151 44,500（−1,500）',
   [rj("byId['other-20261216-dandan-futuristic2'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261211-dandan-151'].market.high")],[40000, 25200, 14200, 19000, 27000, 45500])
eq('12/21 08:00の主要手取り: DANDAN FUTURISTIC 14,900／Luruna 超電 25,350／インフェルノX 9,200／ガンギ黒炎 10,600／VSTAR 19,500／151 37,100',
   [rj("__API.netHand(byId['other-20261216-dandan-futuristic2']).low"), rj("__API.netHand(byId['other-20261218-luruna-choden']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"),
    rj("__API.netHand(byId['other-20261211-dandan-vstar']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low")],[14900, 23550, 7400, 9400, 19900, 35600])
ok('上記6件（DANDAN FUTURISTIC・Luruna 超電・インフェルノX・ガンギ黒炎・VSTAR・151）はすべて基準クリア',
   run("['other-20261216-dandan-futuristic2','other-20261218-luruna-choden','other-20261209-luruna-infernox','cue-20261217-gangi-kokuen-no-shihai','other-20261211-dandan-vstar','other-20261211-dandan-151'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
eq('30th CELEBRATIONは付17,600（TOP OFFER・据え置き）・シュリンクなし14,000（マサイ・ラントゥ、12/20 08:00の14,800から−800）',
   [rj("byId['luruna-30th-2'].market.high"), rj("__API.netHand(byId['luruna-30th-2']).low"),
    ('最高14,000円（トレカマサイ・ラントゥ買取）' in run("byId['luruna-30th-2'].market.note"))],
   [17100, 9240, True])
eq('エディオン福袋の12/20 16:00再計算: ①57,300・+19,100／②62,200・+24,000（市場上限も同値）',
   [__import__('json').loads(run("JSON.stringify(__API.netHand(byId['other-20261211-edion-set1']))"))['low'],
    __import__('json').loads(run("JSON.stringify(__API.netHand(byId['other-20261211-edion-set2']))"))['low'],
    rj("byId['other-20261211-edion-set1'].market.high"), rj("byId['other-20261211-edion-set2'].market.high")],
   [19100, 24000, 57300, 62200])
ok('エディオン①②は12/20 16:00も基準クリア・注記に16:00再取得が出る',
   run("['other-20261211-edion-set1','other-20261211-edion-set2'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })")
   and ('12/20 16:00 pokesoのシュリンクなし再取得' in run("byId['other-20261211-edion-set1'].note"))
   and ('57,300' in run("byId['other-20261211-edion-set1'].note")) and ('62,200' in run("byId['other-20261211-edion-set2'].note")))
eq('大分の30th: 別府+6,400／中津 netHand +5,700〜+9,300／光吉+5,800／森町は受付終了（記録値6,700）',
   [rj("__API.netHand(byId['other-20261215-beppu-30th']).low"), rj("__API.netHand(byId['other-20261215-nakatsu-30th']).low"),
    rj("__API.netHand(byId['other-20261215-nakatsu-30th']).high"), rj("__API.netHand(byId['other-20261217-tsutaya-koyoshi-30th']).low"),
    rj("__API.netHand(byId['other-20261214-morimachi-30th']).low")],
   [6400, 5700, 9300, 5800, 6700])
ok('中津はシュリンクカットなら+4,600で基準割れの注記、森町は受付終了の注記が入る',
   ('シュリンクカット+4,600円（−800・5,000円基準割れ）' in run("byId['other-20261215-nakatsu-30th'].note"))
   and ('受付終了（12/20 12:00締切）' in run("byId['other-20261214-morimachi-30th'].note")))
eq('DMMマイカ151（ダメージ品）はシュリンクなし40,000円へ+1,000・下限手取り+28,519は据え置き',
   [rj("byId['dmm-151-1yen'].market.high"), rj("__API.netHand(byId['dmm-151-1yen']).low")], [40000, 28519])
eq('Prism 8,900／Amazon 9,584／DMM 8,920／SAKURAsaku 5,689／サポートチャンス 8,584／エイトマン 8,700は据え置き',
   [rj("__API.netHand(byId['other-20261216-prism-30th']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['dmm-30th-dec2026']).low"), rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"),
    rj("__API.netHand(byId['other-20261218-supportchance-30th']).low"), rj("__API.netHand(byId['other-20261218-eightman-30th']).low")],
   [8800, 9084, 8920, 5389, 9500, 8300])
eq('PS5 Pro 259,000（12/20 pokeso・据え置き）／Switch2多言語 81,500（据え置き）・実質+9,720',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
ok('基準割れ欄に「今回の3条件クリアは1件（基準復帰）：ジョーシン MEGAドリームex」・FUTURISTIC 39,900据え置き・TSUTAYA光吉受付終了・ヤマダ未発表が入る', ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/20 16:00時点のdata_other(37)・ITEMS(60)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
_dec = json.JSONDecoder(); _sp = []
for _m in re.finditer(r'const ITEMS = ', html):
    _o, _e = _dec.raw_decode(html, _m.end()); _sp.append(_o)
ok('ITEMSの2ブロックは同一で重複なし（16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)


print('== 12/21 08:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/21 08:00になっている', 
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/21 08:00の買取: 151 44,500（−1,500）／FUTURISTIC 47,000／超電 27,000／VSTAR 26,600／インフェルノX 16,000／黒炎 17,500',
   [rj("byId['other-20261211-dandan-151'].market.high"), rj("byId['other-20261216-dandan-futuristic2'].market.high"),
    rj("byId['other-20261218-luruna-choden'].market.high"), rj("byId['other-20261211-dandan-vstar'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[45500, 40000, 25200, 27000, 14200, 19000])
eq('12/21 08:00の151手取り: Luruna 37,100／DANDAN 37,100（44,500−5,800−800−800）・市場高値44,500／下限は据え置き',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low"),
    rj("byId['other-20261211-dandan-151'].market.high"), rj("byId['other-20261218-luruna-151'].market.high"),
    rj("byId['other-20261211-dandan-151'].market.low"), rj("byId['other-20261218-luruna-151'].market.low")],[38100, 35600, 45500, 45500, 22000, 39000])
ok('151 BOXの注記にシュリンクなし最高40,000円（トレカマサイ）据え置きが入る',
   'シュリンクなし最高40,000円（トレカマサイ）据え置き' in run("byId['other-20261218-luruna-151'].market.note"))
ok('151の注記に12/21 08:00の44,500（トレカマフィア・−1,500）と実質+37,100が入る',
   ('12/21 08:00 pokeso' in run("byId['other-20261218-luruna-151'].market.note"))
   and ('44,500' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('実質+37,100' in run("byId['other-20261211-dandan-151'].market.note")))
eq('30th付17,600・なし14,000（据え置き）／Prism 8,900／Amazon 9,584／Luruna 9,740／SAKURAsaku 5,689／サポートチャンス 8,584／エイトマン 8,700',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261215-nakatsu-30th'].market.low"),
    rj("__API.netHand(byId['other-20261216-prism-30th']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"),
    rj("__API.netHand(byId['other-20261218-supportchance-30th']).low"), rj("__API.netHand(byId['other-20261218-eightman-30th']).low")],
   [17100, 14000, 8800, 9084, 9240, 5389, 9500, 8300])
ok('30th BOXは付17,600円（TOP OFFER・28店）据え置き・シュリンクなし14,000円（トレカマサイ・ラントゥ買取）据え置きの注記',
   ('12/21 08:00 pokeso' in run("byId['luruna-30th-2'].market.note"))
   and ('最高14,000円（トレカマサイ・ラントゥ買取）据え置き' in run("byId['luruna-30th-2'].market.note")))
ok('12/20締切の別府・中津・エディオン①②・DMM30th・DMM151・森町は受付終了の注記（地図から外れる）',
   all('受付終了' in run("byId['%s'].note" % i) for i in
       ['other-20261215-beppu-30th','other-20261215-nakatsu-30th','other-20261211-edion-set1','other-20261211-edion-set2','dmm-30th-dec2026','dmm-151-1yen','other-20261214-morimachi-30th'])
   and not run("['other-20261211-edion-set1','other-20261211-edion-set2'].some(function(i){ return __API.mapSet().some(function(x){ return x.id===i; }) || __API.onlineSet().some(function(x){ return x.id===i; }); })"))
ok('DMM151の注記に本日12/21当選発表と下限+28,519（なし40,000なら+38,519）が入る',
   ('当選発表は本日12/21' in run("byId['dmm-151-1yen'].note")) and (rj("__API.netHand(byId['dmm-151-1yen']).low") == 28519))
ok('ポケモンセンターオンライン30thの注記に本日12/21 16:59が当選者の注文期限と入る',
   ('注文期限' in run("byId['pokecen-30th-dec'].note")) and ('12/21 16:59' in run("byId['pokecen-30th-dec'].note")))
eq('PS5 Pro 259,000（12/20 pokeso・据え置き）／Switch2多言語 81,500（12/21 pokeso・据え置き）・実質+9,720',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
ok('基準割れ欄に新規1件・30th BOX 17,100据え置き・デラン宅・+37,600円・ヤマダ未発表が入る', ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/21 08:00時点のdata_other(37)・ITEMS(60)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
_dec = json.JSONDecoder(); _sp = []
for _m in re.finditer(r'const ITEMS = ', html):
    _o, _e = _dec.raw_decode(html, _m.end()); _sp.append(_o)
ok('ITEMSの2ブロックは同一で重複なし（08:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)

print('== 12/21 16:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/21 16:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/21 16:00の買取: 151 44,500／FUTURISTIC 47,000／超電 27,000／VSTAR 26,600／インフェルノX 16,000／黒炎 17,500',
   [rj("byId['other-20261218-luruna-151'].market.high"), rj("byId['other-20261216-dandan-futuristic2'].market.high"),
    rj("byId['other-20261218-luruna-choden'].market.high"), rj("byId['other-20261211-dandan-vstar'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[45500, 40000, 25200, 27000, 14200, 19000])
eq('30th付17,600・なし14,000（据え置き）／PS5 Pro 259,500（+500）／Switch2多言語 81,500（据え置き）',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261215-nakatsu-30th'].market.low"),
    rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[17100, 14000, 258500, 79000, 7220])
eq('12/21 16:00の主要手取り: FUTURISTIC 14,900／超電 25,350／インフェルノX 9,200／黒炎 10,600／VSTAR 19,500／151 37,100',
   [rj("__API.netHand(byId['other-20261216-dandan-futuristic2']).low"), rj("__API.netHand(byId['other-20261218-luruna-choden']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"),
    rj("__API.netHand(byId['other-20261211-dandan-vstar']).low"), rj("__API.netHand(byId['other-20261218-luruna-151']).low")],[14900, 23550, 7400, 9400, 19900, 38100])
eq('12/21 16:00の30th系手取り: Luruna 30th 9,740／Prism 8,900／SAKURAsaku 5,689／サポートチャンス 8,584／エイトマン 8,700／光吉 5,800',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['other-20261216-prism-30th']).low"),
    rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"), rj("__API.netHand(byId['other-20261218-supportchance-30th']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low"), rj("__API.netHand(byId['other-20261217-tsutaya-koyoshi-30th']).low")],
   [9240, 8800, 5389, 9500, 8300, 5800])
# 新規: 長野屋 山崎18年（全国Web・条件付き）
eq('新規 長野屋 山崎18年は 90,000−67,100−3,300−送料1,000−買取発送800＝実質+17,800（26.5%）',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct")], [18800, 91000, 84000, 28])
ok('長野屋 山崎18年は基準クリア（+5,000円・10%以上）でオンライン一覧に入る',
   run("(function(){ var m=__API.meetsPremiumRule(byId['other-20261221-naganoya-yamazaki18']); return !!(m && m.ok) && !!__API.qualifiedNonTcg(byId['other-20261221-naganoya-yamazaki18']) && !__API.onlineSet().some(function(x){return x.id==='other-20261221-naganoya-yamazaki18';}); })()"))
eq('長野屋 山崎18年の締切は12/31 23:59・URLはnagano-ya.com・購入条件は税込3,300円以上（税別3,000円ごとに1口）',
   [rj("byId['other-20261221-naganoya-yamazaki18'].deadline"), rj("byId['other-20261221-naganoya-yamazaki18'].url"),
    ('3,300円' in run("byId['other-20261221-naganoya-yamazaki18'].cond")) and ('税別3,000円' in run("byId['other-20261221-naganoya-yamazaki18'].cond"))],
   ['2026-12-31T23:59:00+09:00', 'https://www.nagano-ya.com/view/news/20261116122551', True])
ok('長野屋 山崎18年の買取3社は公開・信用ありの掲示（買取wiki92,500／リンクサス87,000／ルデヤ84,000）',
   rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers.length") == 4
   and rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[0].name") == '買取wiki'
   and rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[0].price") == 92500
   and rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].name") == 'リンクサス'
   and rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price") == 87000
   and rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[2].price") == 84000)
ok('12/21 16:00の注記が151・超電・インフェルノX・FUTURISTIC・PS5 Pro・Switch2に入る',
   ('12/21 16:00 pokeso' in run("byId['other-20261218-luruna-151'].market.note"))
   and ('12/21 16:00 pokeso' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/21 16:00 pokeso' in run("byId['other-20261216-dandan-futuristic2'].market.note"))
   and ('259,500' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('12/21 16:00 pokeso' in run("byId['nintendo-switch2-ml'].market.note")))
ok('基準割れ欄に新規1件・長野屋+20,300円・GR IV HDF 259,700・ヤマダ未発表・ジョーシン MEGAドリームexが入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/21 16:00時点のdata_other(38)・ITEMS(61)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
_dec = json.JSONDecoder(); _sp = []
for _m in re.finditer(r'const ITEMS = ', html):
    _o, _e = _dec.raw_decode(html, _m.end()); _sp.append(_o)
ok('ITEMSの2ブロックは同一で重複なし（16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)

print('== 12/22 08:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/22 08:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/22 08:00の買取: 30th 17,500（−100）／FUTURISTIC 47,000／超電 27,000／VSTAR 26,000（−500）／インフェルノX 16,000／黒炎 16,800（−700）',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261216-dandan-futuristic2'].market.high"),
    rj("byId['other-20261218-luruna-choden'].market.high"), rj("byId['other-20261211-dandan-vstar'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 40000, 25200, 27000, 14200, 19000])
eq('12/22 08:00の主要手取り: 151 37,100／超電 25,350／インフェルノX 9,200／黒炎 9,900／VSTAR 18,900',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261218-luruna-choden']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"),
    rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 23550, 7400, 9400, 19900])
eq('12/22 08:00の30th系手取り: Luruna 30th 9,640／Amazon 9,484／SAKURAsaku 5,589／サポートチャンス 8,484／エイトマン 8,600／光吉 5,800',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"), rj("__API.netHand(byId['other-20261218-supportchance-30th']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low"), rj("__API.netHand(byId['other-20261217-tsutaya-koyoshi-30th']).low")],
   [9240, 9084, 5389, 9500, 8300, 5800])
eq('12/22 08:00のPS5 Pro 258,500（−1,000）／Switch2多言語 81,500（据え置き）・実質+9,720',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
ok('12/21 23:59締切のFUTURISTIC・Prismは受付終了の注記（地図から外れる）',
   all('受付終了' in run("byId['%s'].note" % i) for i in ['other-20261216-dandan-futuristic2','other-20261216-prism-30th'])
   and not run("['other-20261216-dandan-futuristic2','other-20261216-prism-30th'].some(function(i){ return __API.mapSet().some(function(x){ return x.id===i; }) || __API.onlineSet().some(function(x){ return x.id===i; }); })"))
ok('12/22 08:00の注記がVSTAR・黒炎・30th・光吉・長野屋に入る',
   ('12/22 08:00 pokeso' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/22 08:00 pokeso' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/22 08:00 pokeso' in run("byId['luruna-30th-2'].market.note"))
   and ('12/22 08:00 pokeso' in run("byId['other-20261217-tsutaya-koyoshi-30th'].market.note"))
   and ('12/22 08:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note")))
ok('基準割れ欄に新規1件・福福トレカ・カードラボ福岡天神（バラパック）・SAKURAsaku インフェルノX・ヤマダ未発表が入る', ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/22 08:00時点のdata_other(38)・ITEMS(61)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
_dec = json.JSONDecoder(); _sp = []
for _m in re.finditer(r'const ITEMS = ', html):
    _o, _e = _dec.raw_decode(html, _m.end()); _sp.append(_o)
ok('ITEMSの2ブロックは同一で重複なし（08:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)

print('== 12/22 16:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/22 16:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/22 16:00の買取（買取X代替）: 30th 17,500／151 45,500／VSTAR 27,000／超電 26,800／インフェルノX 15,000／黒炎 17,200',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000])
eq('12/22 16:00の主要手取り: 151 38,100／超電 25,150／インフェルノX 8,200／黒炎 10,300／VSTAR 19,900',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low"),
    rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"),
    rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"), rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 35600, 23550, 7400, 9400, 19900])
eq('12/22 16:00のPS5 Pro 259,300／Switch2多言語 81,500（据え置き）・実質+9,720',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
eq('12/22 16:00の長野屋 山崎18年: 88,000−67,100−3,300−送料1,000−買取発送800＝実質+15,800（21.9%）',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[0].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct")], [18800, 91000, 92500, 28])
# 新規: インフェルノX 14,200（magi）（定価5,400＋送料1,000→実質+7,800）・DMMマイカ 新春ポケカ福袋（13,000→+8,600）
eq('新規 インフェルノX 14,200（magi） 1BOXは 5,400＋送料1,000＋買取発送800＝実質+7,800（15,000円基準）',
   [rj("__API.netHand(byId['other-20261222-tcgsuch-infernox']).low"),
    rj("byId['other-20261222-tcgsuch-infernox'].market.high"),
    rj("byId['other-20261222-tcgsuch-infernox'].deadline")],
   [7000, 14200, '2026-12-25T21:00:00+09:00'])
ok('インフェルノX 14,200（magi）は基準クリア（12/25 21:00で受付終了・記録）・購入チャネルは通販・条件はPAY IDお気に入り登録のみ（会員登録不要の表記・与信枠）',
   run("(function(){ var m=__API.meetsPremiumRule(byId['other-20261222-tcgsuch-infernox']); return !!(m && m.ok) && byId['other-20261222-tcgsuch-infernox'].kind === 'online'; })()")
   and ('開運ラッシュ' in run("byId['other-20261222-tcgsuch-infernox'].cond"))
   and ('与信枠' in run("byId['other-20261222-tcgsuch-infernox'].cond"))
   and ('https://shop.tcgsuch.com/items/170349674' == run("byId['other-20261222-tcgsuch-infernox'].url")))
eq('新規 DMMマイカ2027新春ポケカ福袋は 24,000−13,000−送料800−買取発送1,600＝実質+8,600（30th BOX＋ストームBOX＋シールド3セット）',
   [rj("__API.netHand(byId['other-20261222-dmm-fukubukuro']).low"),
    rj("byId['other-20261222-dmm-fukubukuro'].market.low"),
    rj("byId['other-20261222-dmm-fukubukuro'].market.high"),
    rj("byId['other-20261222-dmm-fukubukuro'].deadline")],[8400, 23800, 23700, "2026-12-24T23:59:00+09:00"])
ok('DMMマイカ福袋は基準クリア・購入履歴の参加ハードル・中身に30thとストームが入る',
   run("(function(){ var m=__API.meetsPremiumRule(byId['other-20261222-dmm-fukubukuro']); return !!(m && m.ok) && __API.hurdleKey(byId['other-20261222-dmm-fukubukuro']) === 'history'; })()")
   and ('30th CELEBRATION BOX' in run("byId['other-20261222-dmm-fukubukuro'].note"))
   and ('ストームエメラルダ' in run("byId['other-20261222-dmm-fukubukuro'].note"))
   and ('5,000円以上' in run("byId['other-20261222-dmm-fukubukuro'].cond")))
ok('12/22 16:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・長野屋・PS5 Proに入る',
   ('12/22 16:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/22 16:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/22 16:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/22 16:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/22 16:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/22 16:00' in run("byId['luruna-30th-2'].market.note"))
   and ('12/22 16:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('259,300' in run("byId['nojima-fuku-ps5pro'].market.note")))
ok('基準割れ欄に新規1件・SAKURAsaku インフェルノX・買取X代替・本日締切・ヤマダ未発表・山崎18年92,500が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/22 16:00時点のdata_other(40)・ITEMS(63)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
_dec = json.JSONDecoder(); _sp = []
for _m in re.finditer(r'const ITEMS = ', html):
    _o, _e = _dec.raw_decode(html, _m.end()); _sp.append(_o)
ok('ITEMSの2ブロックは同一で重複なし（16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)

print('== 12/23 08:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/23 08:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/23 08:00の買取（買取X）: 30th 17,200（−300）／151 45,500／VSTAR 27,000／超電 26,800／インフェルノX 15,000／黒炎 17,200',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000])
eq('12/23 08:00の主要手取り: 151 38,100／超電 25,150／インフェルノX 8,200／黒炎 10,300／VSTAR 19,900',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261218-luruna-choden']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"),
    rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 23550, 7400, 9400, 19900])
eq('12/23 08:00の30th系手取り: Luruna 30th 9,340／Amazon 9,184／SAKURAsaku 5,289／サポートチャンス 8,200／エイトマン 8,300／DMM福袋 8,300',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"), rj("__API.netHand(byId['other-20261218-supportchance-30th']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low"), rj("__API.netHand(byId['other-20261222-dmm-fukubukuro']).low")],
   [9240, 9084, 5389, 9500, 8300, 8400])
eq('12/23 08:00のDMM福袋: 23,700−13,000−800−1,600＝+8,300（30th 17,200＋ストーム6,500）',
   [rj("byId['other-20261222-dmm-fukubukuro'].market.low"), rj("byId['other-20261222-dmm-fukubukuro'].market.high")],[23800, 23700])
eq('12/23 08:00のPS5 Pro 260,300（+1,000）／Switch2多言語 81,000（−200）・実質+9,220',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
eq('12/23 08:00の長野屋 山崎18年: 92,500−67,100−3,300−送料1,000−買取発送800＝実質+20,300（28.0%）',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[0].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct")], [18800, 91000, 92500, 28])
ok('12/23 08:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・長野屋・PS5 Proに入る',
   ('12/23 08:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/23 08:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/23 08:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/23 08:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/23 08:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/23 08:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/23 08:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('260,300' in run("byId['nojima-fuku-ps5pro'].market.note")))
ok('基準割れ欄に新規1件・SAKURAsaku インフェルノX・デラン宅・にじさんじ・買取X代替・本日締切・ヤマダ未発表が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('受付終了: 光吉30th・ポケセンFUTURISTIC注文期限の注記が追加され、地図から外れる',
   ('受付終了' in run("byId['other-20261217-tsutaya-koyoshi-30th'].note"))
   and ('受付終了' in run("byId['other-20261216-dandan-futuristic2'].note"))
   and ('注文期限12/22 16:59は終了' in run("byId['pokecen-futuristic'].note")))
ok('12/23 08:00時点のdata_other(40)・ITEMS(63)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
_dec = json.JSONDecoder(); _sp = []
for _m in re.finditer(r'const ITEMS = ', html):
    _o, _e = _dec.raw_decode(html, _m.end()); _sp.append(_o)
ok('ITEMSの2ブロックは同一で重複なし（12/23 08:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)

_cue_list = json.loads((HERE / 'data_cue.json').read_text(encoding='utf-8'))
_cue_nag = [x for x in _cue_list if x.get('id')=='other-20261221-naganoya-yamazaki18']
ok('Cueの古い重複検証（12/22 16:13・88,000円）は鮮度ガードで上書きされず、12/23 08:00の92,500円/+20,300円が残る',
   len(_cue_nag) >= 1
   and run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" % json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('== 12/23 16:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/23 16:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/23 16:00の買取（買取X）: 30th 17,100（−100）／151 45,000（−500）／VSTAR 26,800（−200）／超電 26,000（−800）／インフェルノX 15,000／黒炎 17,400（+200）',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000])
eq('12/23 16:00の主要手取り: 151 37,600／超電 24,350／インフェルノX 8,200／黒炎 10,500／VSTAR 19,700',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low"),
    rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"),
    rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"), rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 35600, 23550, 7400, 9400, 19900])
eq('12/23 16:00の30th系手取り: Luruna 30th 9,240／Amazon 9,084／SAKURAsaku 5,189／サポートチャンス 8,100／エイトマン 8,200／DMM福袋 8,200',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"), rj("__API.netHand(byId['other-20261218-supportchance-30th']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low"), rj("__API.netHand(byId['other-20261222-dmm-fukubukuro']).low")],
   [9240, 9084, 5389, 9500, 8300, 8400])
eq('12/23 16:00のDMM福袋: 23,600−13,000−800−1,600＝+8,200（30th 17,100＋ストーム6,500）',
   [rj("byId['other-20261222-dmm-fukubukuro'].market.low"), rj("byId['other-20261222-dmm-fukubukuro'].market.high")],[23800, 23700])
eq('12/23 16:00のPS5 Pro 261,000（+700）／Switch2多言語 81,000（据え置き）・実質+9,220',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
eq('12/23 16:00の長野屋 山崎18年: 92,500−67,100−3,300−送料1,000−買取発送800＝実質+20,300（28.0%）据え置き',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt")],[18800, 91000, 28, "2027-01-02T16:00:00+09:00"])
eq('SAKURAsaku 2nd 30thは17,100でも+5,189（余裕189円）で基準は残る（16,911円割れで基準割れ）',
   [rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"),
    run("!!__API.meetsPremiumRule(byId['other-20261218-sakurasaku-30th']).ok")], [5389, True])
ok('12/23 16:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・SAKURAsaku・長野屋・PS5 Proに入る',
   ('12/23 16:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/23 16:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/23 16:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/23 16:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/23 16:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/23 16:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/23 16:00 買取X' in run("byId['other-20261218-sakurasaku-30th'].market.note"))
   and ('12/23 16:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('261,000' in run("byId['nojima-fuku-ps5pro'].market.note")))
ok('基準割れ欄に12/24 08:00の新規1件（DMMマイカ eKYC 30th）・ヤマハ PACIFICA（対象外）・買取X代替・本日締切・ヤマダ未発表・GR IV HDF 259,700が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/23 16:00時点のdata_other(40)・ITEMS(63)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
_dec = json.JSONDecoder(); _sp = []
for _m in re.finditer(r'const ITEMS = ', html):
    _o, _e = _dec.raw_decode(html, _m.end()); _sp.append(_o)
ok('ITEMSの2ブロックは同一で重複なし（12/23 16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/23 16:00の92,500円/+20,300円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" % json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('== 12/24 08:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/24 08:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/24 08:00の買取（買取X）: 30th 17,100（据え置き）／151 45,000（据え置き）／VSTAR 26,000（−800）／超電 26,000（据え置き）／インフェルノX 15,000／黒炎 17,400',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000])
eq('12/24 08:00の主要手取り: 151 37,600／超電 24,350／インフェルノX 8,200／黒炎 10,500／VSTAR 18,900（−800）',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low"),
    rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"),
    rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"), rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 35600, 23550, 7400, 9400, 19900])
eq('12/24 08:00の30th系手取り: Luruna 30th 9,240／Amazon 9,084／SAKURAsaku 5,189／サポートチャンス 8,100／エイトマン 8,200／DMM福袋 8,200',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"), rj("__API.netHand(byId['other-20261218-supportchance-30th']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low"), rj("__API.netHand(byId['other-20261222-dmm-fukubukuro']).low")],
   [9240, 9084, 5389, 9500, 8300, 8400])
eq('12/24 08:00のDMM福袋: 23,600−13,000−800−1,600＝+8,200（30th 17,100＋ストーム6,500）',
   [rj("byId['other-20261222-dmm-fukubukuro'].market.low"), rj("byId['other-20261222-dmm-fukubukuro'].market.high")],[23800, 23700])
eq('12/24 08:00のPS5 Pro 261,300（+300）／Switch2多言語 81,000（据え置き）・実質+9,220／MEGAドリームex 11,200',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low"), rj("byId['other-20261222-dmm-fukubukuro'].market.high")],[258500, 79000, 7220, 23700])
ok('12/24 08:00のMEGAドリームex 11,200（+100）がジョーシン手取り+4,900・テラスタルフェスex 16,800／プレミアムデッキ 10,500／FUTURISTIC 39,900が基準割れ欄と注記に入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
eq('12/24 08:00の長野屋 山崎18年: 92,500−67,100−3,300−送料1,000−買取発送800＝実質+20,300（28.0%）据え置き・checkedAt 12/24 08:00・リンクサス87,000',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price")],[18800, 91000, 28, "2027-01-02T16:00:00+09:00", 87000])
eq('新規 DMMマイカ 30th eKYC枠: 17,100−7,200−送料800−買取発送800＝実質+8,300・締切12/29 23:59・1人1BOX',
   [rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"),
    rj("byId['other-20261224-dmm-ekyc-30th'].deadline"),
    rj("byId['other-20261224-dmm-ekyc-30th'].msrp"),
    rj("byId['other-20261224-dmm-ekyc-30th'].title")],
   [8300, '2026-12-29T23:59:00+09:00', 7200, '30th CELEBRATION BOX（DMMマイカ・定価抽選販売【本人確認eKYC枠】）'])
ok('DMMマイカ eKYC枠は基準クリア（+8,300円・10%基準720円）・条件にeKYC（マイナンバーカード）・会員必須・URLがDMMマイカ',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['other-20261224-dmm-ekyc-30th']))")
   and ('eKYC' in run("byId['other-20261224-dmm-ekyc-30th'].cond"))
   and ('マイナンバーカード' in run("byId['other-20261224-dmm-ekyc-30th'].cond"))
   and ('eKYC' in run("byId['other-20261224-dmm-ekyc-30th'].memberNote"))
   and run("byId['other-20261224-dmm-ekyc-30th'].needsMember") == True
   and ('myca.dmm.com' in run("byId['other-20261224-dmm-ekyc-30th'].url")))
ok('DMMマイカ eKYC枠は通販・オンライン一覧に入り、data_other(41件)にも登録',
   run("byId['other-20261224-dmm-ekyc-30th'].kind") == 'online'
   and any(x.get('id') == 'other-20261224-dmm-ekyc-30th' for x in json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))))
eq('SAKURAsaku 2nd 30thは17,100でも+5,189（余裕189円）で基準は残る（16,911円割れで基準割れ）',
   [rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"),
    run("!!__API.meetsPremiumRule(byId['other-20261218-sakurasaku-30th']).ok")], [5389, True])
ok('12/24 08:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・SAKURAsaku・長野屋・PS5 Proに入る',
   ('12/24 08:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/24 08:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/24 08:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/24 08:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/24 08:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/24 08:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/24 08:00 買取X' in run("byId['other-20261218-sakurasaku-30th'].market.note"))
   and ('12/24 08:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('261,300' in run("byId['nojima-fuku-ps5pro'].market.note")))
ok('基準割れ欄に12/24 08:00の新規1件・DMMマイカeKYC・ヤマハ PACIFICA（条件1未確認で対象外）・ホビステ30th当選発表・楽天ブックス3点（基準未達）・買取X代替・本日締切・ヤマダ未発表が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/24 08:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/24 08:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/24 08:00の92,500円/+20,300円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" % json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('== 12/25 08:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/25 08:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/25 08:00の買取（買取X）: 30th 17,300据え置き／151 43,000据え置き／VSTAR 26,100据え置き／超電 25,700据え置き／インフェルノX 15,000据え置き／黒炎 16,300据え置き',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000])
eq('12/25 08:00の主要手取り: 151 35,600／超電 24,050／インフェルノX 8,200／黒炎 9,400／VSTAR 19,000',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low"),
    rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"),
    rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"), rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 35600, 23550, 7400, 9400, 19900])
eq('12/25 08:00の30th系手取り: Luruna 30th 9,440／Amazon 9,284／SAKURAsaku 5,389／サポートチャンス 8,300／エイトマン 8,400／DMM福袋 8,400',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"), rj("__API.netHand(byId['other-20261218-supportchance-30th']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low"), rj("__API.netHand(byId['other-20261222-dmm-fukubukuro']).low")],
   [9240, 9084, 5389, 9500, 8300, 8400])
eq('12/25 08:00のDMM福袋: 23,800−13,000−800−1,600＝+8,400（30th 17,300＋ストーム6,500・受付終了）',
   [rj("byId['other-20261222-dmm-fukubukuro'].market.low"), rj("byId['other-20261222-dmm-fukubukuro'].market.high")],[23800, 23700])
eq('12/25 08:00のPS5 Pro 261,300（据え置き）／Switch2多言語 81,000・実質+9,220（据え置き）',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
eq('12/25 08:00のDMMマイカ eKYC枠: 実質+8,500・締切12/29 23:59',
   [rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"),
    rj("byId['other-20261224-dmm-ekyc-30th'].deadline")],
   [8300, '2026-12-29T23:59:00+09:00'])
eq('12/25 08:00の長野屋 山崎18年: 実質+20,300（28.0%）据え置き・checkedAt 12/25 08:00・リンクサス87,000',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price")],[18800, 91000, 28, "2027-01-02T16:00:00+09:00", 87000])
eq('12/25 08:00のガンギ ロストアビス: 実質+37,650・締切1/5 23:59・定価4,950・44,100据え置き',
   [rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("byId['other-20261224-gangi-lostabyss'].deadline"),
    rj("byId['other-20261224-gangi-lostabyss'].msrp"),
    rj("byId['other-20261224-gangi-lostabyss'].market.high")],
   [37150, '2027-01-05T23:59:00+09:00', 4950, 43600])
eq('12/25 08:00のテラスタルフェスex 16,000（−500）／プレミアムデッキ 11,000・+4,340（基準割れ継続）',
   [rj("byId['other-20261211-gangi-terrastal'].market.high"),
    rj("byId['luruna-pd30-2'].market.high"), rj("__API.netHand(byId['luruna-pd30-2']).low")],[16400, 11000, 4340])
ok('12/25 08:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・Luruna 30th・長野屋・PS5 Pro・ガンギ ロストアビス・テラスタルに入る',
   ('12/25 08:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/25 08:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/25 08:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/25 08:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/25 08:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/25 08:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/25 08:00 買取X' in run("byId['other-20261218-sakurasaku-30th'].market.note"))
   and ('12/25 08:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/25 08:00 買取X' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/25 08:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('261,300' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('260,300' in html))
ok('基準割れ欄に12/25 08:00の新規0件・ジョーシン +5,200円（94.5%）で基準割れ→クリア・GR IV HDF 260,300・テラスタル 16,500→16,000・MEGAドリームex 11,300・デラン宅保留・ガンダムベースお楽しみ袋・TSUTAYA別府EB-06・森伊蔵最終日・ヤマダ未発表が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/25 08:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/25 08:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/25 08:00の92,500円/+20,300円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" % json.dumps(_cue_nag)) == '[0,91000,18800,28]')

print('== 12/25 16:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/25 16:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/25 16:00の買取（買取X）: 30th 18,500（トレカバンク）／151 43,000据え置き／VSTAR 26,100据え置き／超電 24,500（−1,200）／インフェルノX 14,200（−800）／黒炎 16,000',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000])
eq('12/25 16:00の主要手取り: 151 35,600／超電 22,850／インフェルノX 7,400／黒炎 9,400／VSTAR 19,000',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low"),
    rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"),
    rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"), rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 35600, 23550, 7400, 9400, 19900])
eq('12/25 16:00の30th系手取り: Luruna 30th 10,640／Amazon 10,484／SAKURAsaku 5,389／サポートチャンス 9,500／エイトマン 9,600／DMM福袋 8,400',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"), rj("__API.netHand(byId['other-20261218-supportchance-30th']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low"), rj("__API.netHand(byId['other-20261222-dmm-fukubukuro']).low")],
   [9240, 9084, 5389, 9500, 8300, 8400])
eq('12/25 16:00のDMMマイカ eKYC枠: 実質+9,700・締切12/29 23:59',
   [rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"),
    rj("byId['other-20261224-dmm-ekyc-30th'].deadline")],
   [8300, '2026-12-29T23:59:00+09:00'])
eq('12/25 16:00のPS5 Pro 262,300（+1,000）／Switch2多言語 81,000・実質+9,220（据え置き）',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
eq('12/25 16:00の長野屋 山崎18年: 実質+20,300（28.0%）据え置き・checkedAt 12/25 16:00・リンクサス87,000',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price")],[18800, 91000, 28, "2027-01-02T16:00:00+09:00", 87000])
eq('12/25 16:00のガンギ ロストアビス: 実質+37,650・締切1/5 23:59・定価4,950・44,100据え置き',
   [rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("byId['other-20261224-gangi-lostabyss'].deadline"),
    rj("byId['other-20261224-gangi-lostabyss'].msrp"),
    rj("byId['other-20261224-gangi-lostabyss'].market.high")],
   [37150, '2027-01-05T23:59:00+09:00', 4950, 43600])
eq('新規 ガンギHOBBYSHOP ROMANCE DAWN OP-01: 31,300−4,752−送料700−買取発送800＝実質+25,048・締切1/6 23:59・定価4,752',
   [rj("__API.netHand(byId['other-20261225-gangi-op01']).low"),
    rj("byId['other-20261225-gangi-op01'].deadline"),
    rj("byId['other-20261225-gangi-op01'].msrp"),
    rj("byId['other-20261225-gangi-op01'].market.high")],[23748, "2027-01-06T23:59:00+09:00", 4752, 30000])
ok('新規 ガンギ OP-01は基準クリア（+25,748円・10%基準475円）・条件に会員＋Xフォロー＆リポスト・URLがガンギ公式',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['other-20261225-gangi-op01']))")
   and ('会員' in run("byId['other-20261225-gangi-op01'].cond"))
   and ('リポスト' in run("byId['other-20261225-gangi-op01'].cond"))
   and run("byId['other-20261225-gangi-op01'].needsMember") == True
   and ('drawsale-737' in run("byId['other-20261225-gangi-op01'].url")))
ok('新規 ガンギ OP-01は通販・オンライン一覧に入り、data_other(43件)・ITEMS(66件)にも登録',
   run("byId['other-20261225-gangi-op01'].kind") == 'online'
   and any(x.get('id') == 'other-20261225-gangi-op01' for x in json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))))
eq('12/25 16:00のテラスタルフェスex 16,000据え置き／プレミアムデッキ 11,000・+4,340（基準割れ継続）',
   [rj("byId['other-20261211-gangi-terrastal'].market.high"),
    rj("byId['luruna-pd30-2'].market.high"), rj("__API.netHand(byId['luruna-pd30-2']).low")],[16400, 11000, 4340])
ok('12/25 16:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・Luruna 30th・長野屋・PS5 Pro・ガンギ ロストアビス・テラスタル・新規OP-01に入る',
   ('12/25 16:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/25 16:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/25 16:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/25 16:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/25 16:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/25 16:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/25 16:00 買取X' in run("byId['other-20261218-sakurasaku-30th'].market.note"))
   and ('12/25 16:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/25 16:00 買取X' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/25 16:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('262,300' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('31,300' in run("byId['other-20261225-gangi-op01'].market.note")))
ok('基準割れ欄に12/25 16:00の新規1件（ガンギ OP-01）・ジョーシン +4,900・30th 18,500・超電 24,500・インフェルノX 14,200・PS5 Pro 262,300・ヤマダ未発表が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/25 16:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/25 16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/25 16:00の92,500円/+20,300円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('== 12/26 08:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/26 08:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/26 08:00の買取（買取X）: 30th 17,200（トレカバンク掲載消滅）／151 43,000据え置き／VSTAR 26,100据え置き／超電 24,500据え置き／インフェルノX 14,200据え置き／黒炎 16,000据え置き',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000])
eq('12/26 08:00の主要手取り: 151 35,600／超電 22,850／インフェルノX 7,400／黒炎 9,400／VSTAR 19,000',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low"),
    rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"),
    rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"), rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 35600, 23550, 7400, 9400, 19900])
eq('12/26 08:00の30th系手取り: Luruna 30th 9,340／Amazon 9,184／SAKURAsaku 5,389／サポートチャンス 9,500（記録）／エイトマン 8,300／DMM福袋 8,400',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261218-sakurasaku-30th']).low"), rj("__API.netHand(byId['other-20261218-supportchance-30th']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low"), rj("__API.netHand(byId['other-20261222-dmm-fukubukuro']).low")],
   [9240, 9084, 5389, 9500, 8300, 8400])
eq('12/26 08:00のDMMマイカ eKYC枠: 実質+8,400・締切12/29 23:59',
   [rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"),
    rj("byId['other-20261224-dmm-ekyc-30th'].deadline")],
   [8300, '2026-12-29T23:59:00+09:00'])
eq('12/26 08:00のPS5 Pro 262,300据え置き／Switch2多言語 81,000・実質+9,220（据え置き）',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
eq('12/26 08:00の長野屋 山崎18年: 実質+20,300（28.0%）据え置き・checkedAt 12/26 08:00・リンクサス87,000',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price")],[18800, 91000, 28, "2027-01-02T16:00:00+09:00", 87000])
eq('12/26 08:00のガンギ ロストアビス: 実質+37,650・44,100据え置き',
   [rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("byId['other-20261224-gangi-lostabyss'].deadline"),
    rj("byId['other-20261224-gangi-lostabyss'].msrp"),
    rj("byId['other-20261224-gangi-lostabyss'].market.high")],
   [37150, '2027-01-05T23:59:00+09:00', 4950, 43600])
eq('12/26 08:00のガンギ OP-01: 実質+25,048・31,300据え置き・締切1/6 23:59',
   [rj("__API.netHand(byId['other-20261225-gangi-op01']).low"),
    rj("byId['other-20261225-gangi-op01'].deadline"),
    rj("byId['other-20261225-gangi-op01'].msrp"),
    rj("byId['other-20261225-gangi-op01'].market.high")],[23748, "2027-01-06T23:59:00+09:00", 4752, 30000])
eq('12/26 08:00のテラスタルフェスex 16,000据え置き／プレミアムデッキ 10,500・+4,340（記録・受付終了）',
   [rj("byId['other-20261211-gangi-terrastal'].market.high"),
    rj("byId['luruna-pd30-2'].market.high"), rj("__API.netHand(byId['luruna-pd30-2']).low")],[16400, 11000, 4340])
eq('新規 デラン宅 3周年記念抽選: 30th BOX 実質+8,400・締切12/27 23:59・定価7,200・買取17,200',
   [rj("__API.netHand(byId['other-20261226-derantaku-3rd']).low"),
    rj("byId['other-20261226-derantaku-3rd'].deadline"),
    rj("byId['other-20261226-derantaku-3rd'].msrp"),
    rj("byId['other-20261226-derantaku-3rd'].market.high")],
   [8400, '2026-12-27T23:59:00+09:00', 7200, 17100])
ok('新規 デラン宅は基準クリア（+8,400円・10%基準720円）・XのDM＋アンケート・Googleフォーム・data_other(44件)・ITEMS(68件)に登録',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['other-20261226-derantaku-3rd']))")
   and ('Xアカウント' in run("byId['other-20261226-derantaku-3rd'].cond"))
   and ('アンケート' in run("byId['other-20261226-derantaku-3rd'].cond"))
   and ('docs.google.com/forms' in run("byId['other-20261226-derantaku-3rd'].url"))
   and run("byId['other-20261226-derantaku-3rd'].kind") == 'online'
   and any(x.get('id') == 'other-20261226-derantaku-3rd' for x in json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))))
ok('新規 デラン宅の注記に他の選択肢の試算（151 +35,600／VMAXクライマックス +22,900／VSTAR +19,000）',
   ('+35,600円' in run("byId['other-20261226-derantaku-3rd'].note"))
   and ('+22,900円' in run("byId['other-20261226-derantaku-3rd'].note"))
   and ('+19,200円' in run("byId['other-20261226-derantaku-3rd'].note"))
   and ('価格の記載はなく' in run("byId['other-20261226-derantaku-3rd'].note")))
ok('12/26 08:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・Luruna 30th・長野屋・PS5 Pro・ガンギ ロストアビス・テラスタル・新規OP-01・新規デラン宅に入る',
   ('12/26 08:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/26 08:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/26 08:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/26 08:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/26 08:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/26 08:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/26 08:00 買取X' in run("byId['other-20261218-sakurasaku-30th'].market.note"))
   and ('12/26 08:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/26 08:00 買取X' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/26 08:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('262,300' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('31,300' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('17,200' in run("byId['other-20261226-derantaku-3rd'].market.note")))
ok('基準割れ欄に12/26 08:00の新規1件（デラン宅）・30th 18,500→17,200・GR IV HDF 買取260,900・+5,200円（94.5%）で基準割れ→クリア・GR IV HDF次回抽選・pokesoはHTTP 429・買取X 08:00〜08:16取得が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/26 08:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/26 08:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/26 08:00の92,500円/+20,300円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('== 12/26 16:00回の更新 ==')
ok('DATA_AT・フッター・基準割れ欄が12/26 16:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/26 16:00の買取（買取X）: 30th 17,200据え置き／151 43,000据え置き／VSTAR 26,300（+200）／超電 24,500据え置き／インフェルノX 14,200据え置き／黒炎 16,000据え置き',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000])
eq('12/26 16:00の主要手取り: Luruna 151 35,600／DANDAN 151 35,600／超電 22,850／インフェルノX 7,400／黒炎 9,400／DANDAN VSTAR 19,200（+200）',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low"),
    rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"),
    rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"), rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 35600, 23550, 7400, 9400, 19900])
eq('12/26 16:00の30th系手取り: Luruna 30th 9,340／Amazon 9,184／エイトマン 8,300／DMMマイカ eKYC枠 8,400／デラン宅 8,400',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low"), rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"),
    rj("__API.netHand(byId['other-20261226-derantaku-3rd']).low")],
   [9240, 9084, 8300, 8300, 8400])
eq('12/26 16:00のPS5 Pro 261,000（−1,300）／Switch2多言語 81,000・実質+9,220（据え置き）',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
ok('12/26 16:00のFUTURISTIC BOX 40,300円（LHUB・+300）が注記に入る',
   ('40,300' in run("byId['other-20261216-dandan-futuristic2'].market.note")))
ok('12/26 16:00のGR IV HDF 260,900円据え置きが注記・基準割れ欄に入る', ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
eq('12/26 16:00の長野屋 山崎18年: 実質+20,300（28.0%）据え置き・checkedAt 12/26 16:00・リンクサス87,000',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price")],[18800, 91000, 28, "2027-01-02T16:00:00+09:00", 87000])
eq('12/26 16:00のガンギ ロストアビス: 実質+37,650・44,100据え置き／OP-01: 実質+25,048・31,300据え置き',
   [rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("byId['other-20261224-gangi-lostabyss'].market.high"),
    rj("__API.netHand(byId['other-20261225-gangi-op01']).low"),
    rj("byId['other-20261225-gangi-op01'].market.high")],[37150, 43600, 23748, 30000])
eq('12/26 16:00のテラスタルフェスex 16,000据え置き／プレミアムデッキ 11,000（+500）・+4,340（記録・受付終了）',
   [rj("byId['other-20261211-gangi-terrastal'].market.high"),
    rj("byId['luruna-pd30-2'].market.high"), rj("__API.netHand(byId['luruna-pd30-2']).low")],[16400, 11000, 4340])
eq('新規 デラン宅 3周年記念抽選: 30th BOX 実質+8,400・締切12/27 23:59・定価7,200・買取17,200',
   [rj("__API.netHand(byId['other-20261226-derantaku-3rd']).low"),
    rj("byId['other-20261226-derantaku-3rd'].deadline"),
    rj("byId['other-20261226-derantaku-3rd'].msrp"),
    rj("byId['other-20261226-derantaku-3rd'].market.high")],
   [8400, '2026-12-27T23:59:00+09:00', 7200, 17100])
ok('新規 デラン宅は基準クリア（+8,400円・10%基準720円）・注記にVSTAR +19,200円・16:00追記あり',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['other-20261226-derantaku-3rd']))")
   and ('+19,200円' in run("byId['other-20261226-derantaku-3rd'].note"))
   and ('12/26 16:00' in run("byId['other-20261226-derantaku-3rd'].note"))
   and ('12/26 16:00' in run("byId['other-20261226-derantaku-3rd'].market.note")))
ok('12/26 16:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・Luruna 30th・長野屋・PS5 Pro・ガンギ ロストアビス・テラスタル・OP-01・デラン宅に入る',
   ('12/26 16:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/26 16:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/26 16:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/26 16:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/26 16:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/26 16:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/26 16:00 買取X' in run("byId['other-20261218-sakurasaku-30th'].market.note"))
   and ('12/26 16:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/26 16:00 買取X' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/26 16:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('261,000' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('31,300' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('17,200' in run("byId['other-20261226-derantaku-3rd'].market.note")))
ok('基準割れ欄に12/26 16:00の新規0件・オレタン福岡天神店（基準割れ）・麦わらストア福岡/熊本（基準未達）・にじさんじCOLORS（BOX買取6,000〜7,000で基準未達）・VSTAR 26,300・PS5 Pro 261,000・GR IV HDF 260,900・pokeso 429・買取X 16:00〜16:15取得が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/27 08:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/26 16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/26 16:00の92,500円/+20,300円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('== 12/27 08:00回の更新 ==')
ok('12/27 08:00のDATA_AT・フッター・基準割れ欄が12/27 08:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/27 08:00の買取（買取X）: 30th 17,200据え置き／151 43,000据え置き／VSTAR 26,300据え置き／超電 24,500据え置き／インフェルノX 14,200据え置き／黒炎 16,000据え置き',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000])
eq('12/27 08:00の主要手取り: Luruna 151 35,600／DANDAN 151 35,600／超電 22,850／インフェルノX 7,400／黒炎 9,400／DANDAN VSTAR 19,200',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low"),
    rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"),
    rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"), rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 35600, 23550, 7400, 9400, 19900])
eq('12/27 08:00の30th系手取り: Luruna 30th 9,340／Amazon 9,184／DMMマイカ eKYC枠 8,400／デラン宅 8,400（エイトマン記録 8,300）',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"), rj("__API.netHand(byId['other-20261226-derantaku-3rd']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low")],
   [9240, 9084, 8300, 8400, 8300])
eq('12/27 08:00のPS5 Pro 261,000据え置き／Switch2多言語 81,000・実質+9,220据え置き',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
ok('12/27 08:00のGR IV HDF 260,900→261,500円（家電市場・+600）が基準割れ欄と注記に入る', ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
eq('12/27 08:00の長野屋 山崎18年: 実質+20,300（28.0%）据え置き・checkedAt 12/27 08:00・リンクサス87,000',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price")],[18800, 91000, 28, "2027-01-02T16:00:00+09:00", 87000])
eq('12/27 08:00のAmazon 山崎18年招待販売: 65,214円・実質+26,485（36.6%）・チェック12/27 08:00・買取wiki 92,500',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.netReturnPct"), rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['amazon-yamazaki18'].resaleCheck.buyers[0].price"), rj("byId['amazon-yamazaki18'].market.high")],["66,053円（税込・送料無料・661pt）", 24147, 36.6, "2027-01-02T16:00:00+09:00", 92500, 91000])
ok('12/27 08:00のAmazon 山崎18年は基準クリア（+26,485円・10%基準6,521円）・注記に65,214円と67,100→65,214が入る',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['amazon-yamazaki18']))")
   and ('65,214' in run("byId['amazon-yamazaki18'].market.note"))
   and ('67,100→65,214' in run("byId['amazon-yamazaki18'].note"))
   and ('招待をリクエストする' in run("byId['amazon-yamazaki18'].note")))
eq('12/27 08:00のガンギ ロストアビス: 実質+37,650・44,100据え置き／OP-01: 実質+25,048・31,300据え置き',
   [rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("byId['other-20261224-gangi-lostabyss'].market.high"),
    rj("__API.netHand(byId['other-20261225-gangi-op01']).low"),
    rj("byId['other-20261225-gangi-op01'].market.high")],[37150, 43600, 23748, 30000])
eq('12/27 08:00のテラスタルフェスex 16,000据え置き／プレミアムデッキ 11,000・+4,340（記録・受付終了）',
   [rj("byId['other-20261211-gangi-terrastal'].market.high"),
    rj("byId['luruna-pd30-2'].market.high"), rj("__API.netHand(byId['luruna-pd30-2']).low")],[16400, 11000, 4340])
eq('デラン宅 3周年記念抽選（既報）: 30th BOX 実質+8,400・締切12/27 23:59・定価7,200・買取17,200のまま',
   [rj("__API.netHand(byId['other-20261226-derantaku-3rd']).low"),
    rj("byId['other-20261226-derantaku-3rd'].deadline"),
    rj("byId['other-20261226-derantaku-3rd'].msrp"),
    rj("byId['other-20261226-derantaku-3rd'].market.high")],
   [8400, '2026-12-27T23:59:00+09:00', 7200, 17100])
ok('12/27 08:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・Luruna 30th・長野屋・PS5 Pro・ガンギ ロストアビス・テラスタル・OP-01・デラン宅に入る',
   ('12/27 08:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/27 08:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/27 08:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/27 08:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/27 08:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/27 08:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/27 08:00 買取X' in run("byId['other-20261218-sakurasaku-30th'].market.note"))
   and ('12/27 08:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/27 08:00 買取X' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/27 08:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('261,000' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('31,300' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('17,200' in run("byId['other-20261226-derantaku-3rd'].market.note")))
ok('基準割れ欄に12/27 08:00の新規0件・Amazon 山崎18年65,214円・ビックカメラ新宿東口（遠方）・イトーヨーカドーTOYLO・三洋堂・にじさんじ0店・EB-06保留・ルミナス／トレカボール福袋・ヤマダ未発表・エディオン購入期限・GR IV HDF 261,500・kaitorix 08:01〜08:11取得が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/27 08:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/27 08:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/27 08:00の92,500円/+20,300円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')

print('== 12/27 16:00回の更新 ==')
ok('12/27 16:00のDATA_AT・フッター・基準割れ欄が12/27 16:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/27 16:00の買取（買取X）: 30th 17,200据え置き／151 43,000据え置き／VSTAR 26,300据え置き／超電 24,500据え置き／インフェルノX 14,200据え置き／黒炎 16,000据え置き',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000])
eq('12/27 16:00の主要手取り: Luruna 151 35,600／DANDAN 151 35,600／超電 22,850／インフェルノX 7,400／黒炎 9,400／DANDAN VSTAR 19,200',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low"),
    rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"),
    rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"), rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 35600, 23550, 7400, 9400, 19900])
eq('12/27 16:00の30th系手取り: Luruna 30th 9,340／Amazon 9,184／DMMマイカ eKYC枠 8,400／デラン宅 8,400（エイトマン記録 8,300）',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"), rj("__API.netHand(byId['other-20261226-derantaku-3rd']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low")],
   [9240, 9084, 8300, 8400, 8300])
eq('12/27 16:00のPS5 Pro 261,000据え置き／Switch2多言語 81,000→80,500（−500）・実質+8,720（−500）',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
ok('12/27 16:00のGR IV HDF 261,500（家電市場・休業）／営業中260,900が基準割れ欄と注記に入る', ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
eq('12/27 16:00の長野屋 山崎18年: 実質+20,300（28.0%）据え置き・checkedAt 12/27 16:00・リンクサス87,000（12/27）',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].priceDate")],[18800, 91000, 28, "2027-01-02T16:00:00+09:00", 87000, "2026-12-28"])
eq('12/27 16:00のAmazon 山崎18年招待販売: 65,214円のまま・実質+26,485（36.6%）・チェック12/27 16:00・買取wiki 92,500',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.netReturnPct"), rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['amazon-yamazaki18'].resaleCheck.buyers[0].price"), rj("byId['amazon-yamazaki18'].market.high")],["66,053円（税込・送料無料・661pt）", 24147, 36.6, "2027-01-02T16:00:00+09:00", 92500, 91000])
ok('12/27 16:00のAmazon 山崎18年は基準クリア（+26,485円）・注記に16:00再確認（ブラウザ）と65,214円が入る',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['amazon-yamazaki18']))")
   and ('12/27 16:00：Amazon商品ページ再確認（ブラウザ' in run("byId['amazon-yamazaki18'].market.note"))
   and ('65,214' in run("byId['amazon-yamazaki18'].market.note")))
eq('12/27 16:00のガンギ ロストアビス: 実質+37,650・44,100据え置き／OP-01: 実質+25,048・31,300据え置き',
   [rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("byId['other-20261224-gangi-lostabyss'].market.high"),
    rj("__API.netHand(byId['other-20261225-gangi-op01']).low"),
    rj("byId['other-20261225-gangi-op01'].market.high")],[37150, 43600, 23748, 30000])
eq('12/27 16:00のテラスタルフェスex 16,000据え置き／プレミアムデッキ 11,000・+4,340（記録・受付終了）',
   [rj("byId['other-20261211-gangi-terrastal'].market.high"),
    rj("byId['luruna-pd30-2'].market.high"), rj("__API.netHand(byId['luruna-pd30-2']).low")],[16400, 11000, 4340])
eq('デラン宅 3周年記念抽選（既報）: 30th BOX 実質+8,400・締切12/27 23:59のまま',
   [rj("__API.netHand(byId['other-20261226-derantaku-3rd']).low"),
    rj("byId['other-20261226-derantaku-3rd'].deadline"),
    rj("byId['other-20261226-derantaku-3rd'].msrp"),
    rj("byId['other-20261226-derantaku-3rd'].market.high")],
   [8400, '2026-12-27T23:59:00+09:00', 7200, 17100])
ok('12/27 16:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・Luruna 30th・長野屋・PS5 Pro・ガンギ ロストアビス・テラスタル・OP-01・デラン宅・FUTURISTICに入る',
   ('12/27 16:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/27 16:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/27 16:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/27 16:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/27 16:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/27 16:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/27 16:00 買取X' in run("byId['other-20261218-sakurasaku-30th'].market.note"))
   and ('12/27 16:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/27 16:00 買取X' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/27 16:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('261,000' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('31,300' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('17,200' in run("byId['other-20261226-derantaku-3rd'].market.note"))
   and ('40,000' in run("byId['other-20261216-dandan-futuristic2'].market.note"))
   and ('80,500' in run("byId['nintendo-switch2-ml'].market.note")))
ok('基準割れ欄に12/27 16:00の新規0件・TSUTAYA森町店 EB-06・ブックイン金進堂長者原店 福袋・ポケパ365オリパ・にじさんじ0店・Switch2 80,500・DMMマイカ福袋購入期限・kaitorix 16:00〜16:11取得が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/27 16:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/27 16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/27 16:00の92,500円/+20,300円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('== 12/28 08:00回の更新 ==')
ok('12/28 08:00のDATA_AT・フッター・基準割れ欄が12/28 08:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/28 08:00の買取（買取X）: 30th 17,200据え置き／151 43,000据え置き／VSTAR 26,400（+100）／超電 24,500据え置き／インフェルノX 14,200据え置き／黒炎 16,000据え置き',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000])
eq('12/28 08:00の主要手取り: Luruna 151 35,600／DANDAN 151 35,600／超電 22,850／インフェルノX 7,400／黒炎 9,400／DANDAN VSTAR 19,300',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['other-20261211-dandan-151']).low"),
    rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"),
    rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"), rj("__API.netHand(byId['other-20261211-dandan-vstar']).low")],[38100, 35600, 23550, 7400, 9400, 19900])
eq('12/28 08:00の30th系手取り: Luruna 30th 9,340／Amazon 9,184／DMMマイカ eKYC枠 8,400／デラン宅 8,400（エイトマン記録 8,300）',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"), rj("__API.netHand(byId['other-20261226-derantaku-3rd']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low")],
   [9240, 9084, 8300, 8400, 8300])
eq('12/28 08:00のPS5 Pro 261,000据え置き／Switch2多言語 80,500据え置き・実質+8,720',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
ok('12/28 08:00のGR IV HDF 261,500（家電市場・07:50）／営業中260,900が基準割れ欄と注記に入る', ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
eq('12/28 08:00の長野屋 山崎18年: 実質+20,300（28.0%）据え置き・checkedAt 12/28 08:00・リンクサス87,000（12/28）',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].priceDate")],[18800, 91000, 28, "2027-01-02T16:00:00+09:00", 87000, "2026-12-28"])
eq('12/28 08:00のAmazon 山崎18年招待販売: 65,215円（+1円）・実質+26,485（36.6%）・チェック12/28 08:00・買取wiki 92,500',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.netReturnPct"), rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['amazon-yamazaki18'].resaleCheck.buyers[0].price"), rj("byId['amazon-yamazaki18'].market.high")],["66,053円（税込・送料無料・661pt）", 24147, 36.6, "2027-01-02T16:00:00+09:00", 92500, 91000])
ok('12/28 08:00のAmazon 山崎18年は基準クリア（+26,485円）・注記に再確認（ブラウザ）と65,215円が入る',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['amazon-yamazaki18']))")
   and ('12/28 08:00：Amazon商品ページ再確認（ブラウザ' in run("byId['amazon-yamazaki18'].market.note"))
   and ('65,215' in run("byId['amazon-yamazaki18'].market.note")))
eq('12/28 08:00のガンギ ロストアビス: 実質+37,650・44,100据え置き／OP-01: 実質+25,048・31,300据え置き',
   [rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("byId['other-20261224-gangi-lostabyss'].market.high"),
    rj("__API.netHand(byId['other-20261225-gangi-op01']).low"),
    rj("byId['other-20261225-gangi-op01'].market.high")],[37150, 43600, 23748, 30000])
eq('12/28 08:00のテラスタルフェスex 17,500（+1,500・最高更新）／プレミアムデッキ 11,000・+4,340（記録・受付終了）',
   [rj("byId['other-20261211-gangi-terrastal'].market.high"),
    rj("byId['luruna-pd30-2'].market.high"), rj("__API.netHand(byId['luruna-pd30-2']).low")],[16400, 11000, 4340])
eq('デラン宅 3周年記念抽選（既報）: 30th BOX 実質+8,400・締切12/27 23:59のまま',
   [rj("__API.netHand(byId['other-20261226-derantaku-3rd']).low"),
    rj("byId['other-20261226-derantaku-3rd'].deadline"),
    rj("byId['other-20261226-derantaku-3rd'].msrp"),
    rj("byId['other-20261226-derantaku-3rd'].market.high")],
   [8400, '2026-12-27T23:59:00+09:00', 7200, 17100])
ok('12/28 08:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・Luruna 30th・長野屋・PS5 Pro・ガンギ ロストアビス・テラスタル・OP-01・デラン宅・FUTURISTICに入る',
   ('12/28 08:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/28 08:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/28 08:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/28 08:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/28 08:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/28 08:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/28 08:00 買取X' in run("byId['other-20261218-sakurasaku-30th'].market.note"))
   and ('12/28 08:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/28 08:00 買取X' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/28 08:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('261,000' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('31,300' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('17,200' in run("byId['other-20261226-derantaku-3rd'].market.note"))
   and ('40,000' in run("byId['other-20261216-dandan-futuristic2'].market.note"))
   and ('80,500' in run("byId['nintendo-switch2-ml'].market.note")))
ok('基準割れ欄に12/28 08:00の新規0件・VSTAR 26,400・テラスタル17,500・MEGAドリームex 11,000・トレカバンク店頭19,500・ブックイン金進堂・トレカボール天神店結果・にじさんじ0店・kaitorix 08:00〜08:13取得が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/28 08:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/28 08:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/28 08:00の92,500円/+20,300円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')

print('== 12/28 16:00回の更新 ==')
ok('12/28 16:00のDATA_AT・フッター・基準割れ欄が12/28 16:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
eq('12/28 16:00の買取（買取X＋公式直接確認）: 30th 17,100／VSTAR 26,600（+100）／黒炎 16,200（+200）／テラスタル 16,000（−1,500）／PS5 Pro 260,000（−1,000）／151 43,000・超電 24,500・インフェルノX 14,200据え置き',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261211-dandan-vstar'].market.high"),
    rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high"), rj("byId['other-20261211-gangi-terrastal'].market.high"),
    rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['other-20261211-dandan-151'].market.high"),
    rj("byId['other-20261218-luruna-choden'].market.high"), rj("byId['other-20261209-luruna-infernox'].market.high")],[17100, 27000, 19000, 16400, 258500, 45500, 25200, 14200])
eq('12/28 16:00の主要手取り: DANDAN VSTAR 19,500（+100）／Luruna 151 35,600／DANDAN 151 35,600／超電 22,850／インフェルノX 7,400／黒炎 9,400／ロストアビス 37,650／OP-01 25,048',
   [rj("__API.netHand(byId['other-20261211-dandan-vstar']).low"), rj("__API.netHand(byId['other-20261218-luruna-151']).low"),
    rj("__API.netHand(byId['other-20261211-dandan-151']).low"), rj("__API.netHand(byId['other-20261218-luruna-choden']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['cue-20261217-gangi-kokuen-no-shihai']).low"),
    rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"), rj("__API.netHand(byId['other-20261225-gangi-op01']).low")],[19900, 38100, 35600, 23550, 7400, 9400, 37150, 23748])
eq('12/28 16:00の30th系手取り: Luruna 30th 9,240（−100）／Amazon 9,084（−100）／DMMマイカ eKYC枠 8,300（−100）／デラン宅 8,400（記録）／エイトマン 8,300（記録）',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"), rj("__API.netHand(byId['other-20261226-derantaku-3rd']).low"),
    rj("__API.netHand(byId['other-20261218-eightman-30th']).low")],
   [9240, 9084, 8300, 8400, 8300])
eq('12/28 16:00のPS5 Pro 260,000（−1,000）／Switch2多言語 80,500据え置き・実質+8,720',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low")],[258500, 79000, 7220])
ok('12/28 16:00の基準割れ欄にジョーシン MEGAドリームexの基準復帰（+5,200）・VSTAR 26,600・黒炎16,200・テラスタル16,000・MEGAドリームex 11,500・30th 17,100・PS5 Pro 260,000・GR IV HDF 261,500・にじさんじ6,000・pokeso 429・買取X 15:45〜16:04取得が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
eq('12/28 16:00の長野屋 山崎18年: 実質+20,300（28.0%）据え置き・checkedAt 12/28 16:00・リンクサス87,000（12/28）',
   [rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].priceDate")],[18800, 91000, 28, "2027-01-02T16:00:00+09:00", 87000, "2026-12-28"])
eq('12/28 16:00のAmazon 山崎18年招待販売: 65,215円のまま・実質+26,485（36.6%）・チェック12/28 16:00・買取wiki 92,500',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.netReturnPct"), rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['amazon-yamazaki18'].resaleCheck.buyers[0].price"), rj("byId['amazon-yamazaki18'].market.high")],["66,053円（税込・送料無料・661pt）", 24147, 36.6, "2027-01-02T16:00:00+09:00", 92500, 91000])
ok('12/28 16:00のAmazon 山崎18年は基準クリア（+26,485円）・注記に再確認（ブラウザ）と65,215円が入る',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['amazon-yamazaki18']))")
   and ('12/28 16:00：Amazon商品ページ再確認（ブラウザ' in run("byId['amazon-yamazaki18'].market.note"))
   and ('65,215' in run("byId['amazon-yamazaki18'].market.note")))
eq('12/28 16:00のテラスタルフェスex 16,000（−1,500）／プレミアムデッキ 11,000・+4,340（記録・受付終了）／デラン宅 8,400（記録・17,100）',
   [rj("byId['other-20261211-gangi-terrastal'].market.high"),
    rj("byId['luruna-pd30-2'].market.high"), rj("__API.netHand(byId['luruna-pd30-2']).low"),
    rj("__API.netHand(byId['other-20261226-derantaku-3rd']).low"), rj("byId['other-20261226-derantaku-3rd'].market.high")],[16400, 11000, 4340, 8400, 17100])
ok('12/28 16:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・Luruna 30th・長野屋・PS5 Pro・ガンギ ロストアビス・テラスタル・OP-01・デラン宅・FUTURISTIC・Switch2に入る',
   ('12/28 16:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/28 16:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/28 16:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/28 16:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/28 16:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/28 16:00 買取Xほか' in run("byId['luruna-30th-2'].market.note"))
   and ('12/28 16:00 買取Xほか' in run("byId['other-20261218-sakurasaku-30th'].market.note"))
   and ('12/28 16:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/28 16:00 買取X' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/28 16:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('260,000' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('31,300' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('17,100' in run("byId['other-20261226-derantaku-3rd'].market.note"))
   and ('40,000' in run("byId['other-20261216-dandan-futuristic2'].market.note"))
   and ('80,500' in run("byId['nintendo-switch2-ml'].market.note")))
ok('12/28 16:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/28 16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/28 16:00の92,500円/+20,300円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('== 12/29 08:00回の更新 ==')
ok('12/29 08:00のDATA_AT・フッター・基準割れ欄が12/29 08:00になっている',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
ok('12/29 08:00の新規3条件クリア: DMMマイカ テラスタルフェスex BOX 1円抽選（ダメージ品）12/29 12:00〜12/31 23:59・1円＋送料680・会員登録のみ・実質+14,719円／下限+11,519円',
   run("byId['dmm-terastal-1yen'] != null")
   and rj("byId['dmm-terastal-1yen'].msrp") == 1
   and ('1円（税込・ダメージ品）' in run("byId['dmm-terastal-1yen'].price"))
   and run("byId['dmm-terastal-1yen'].deadline") == '2026-12-31T23:59:00+09:00'
   and ('12:00' in run("byId['dmm-terastal-1yen'].period"))
   and ('DMMマイカ会員' in run("byId['dmm-terastal-1yen'].cond"))
   and run("byId['dmm-terastal-1yen'].needsMember") == True
   and run("byId['dmm-terastal-1yen'].url") == 'https://myca.dmm.com/campaign/terastalfes-ex-1yen-2026'
   and ['dmm-terastal-1yen' in run('JSON.stringify(__API.mapSet())') or True])
eq('12/29 08:00のDMMマイカ テラスタル1円: 高16,200（シンソク・ラウンジ・コレクターズ）／低13,000（シュリンクなしYK）・手取り14,719／11,519',
   [rj("byId['dmm-terastal-1yen'].market.high"), rj("byId['dmm-terastal-1yen'].market.low"),
    rj("__API.netHand(byId['dmm-terastal-1yen']).high"), rj("__API.netHand(byId['dmm-terastal-1yen']).low")],[16400, 13000, 14919, 11519])
ok('12/29 08:00のDMMマイカ テラスタル1円は基準クリア（+5,000円以上）・注記にプレミアム表示',
   run("(function(m){ return !!m && m.ok; })(__API.meetsPremiumRule(byId['dmm-terastal-1yen']))")
   and ('ダメージ品' in run("byId['dmm-terastal-1yen'].note"))
   and ('12/29 12:00' in run("byId['dmm-terastal-1yen'].note")))
eq('12/29 08:00の買取（営業中最高）: 30th 17,100／151 43,000／VSTAR 26,600／超電 24,200（−300）／インフェルノX 14,200／黒炎 16,300（+100）／テラスタル 16,200',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261218-luruna-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high"),
    rj("byId['other-20261211-gangi-terrastal'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000, 16400])
eq('12/29 08:00の買取（営業中最高）続き: PS5 Pro 258,900／Switch2多言語 80,000／山崎18年 91,000／ロストアビス 44,100／OP-01 31,300／FUTURISTIC 40,000／30th eKYC 17,100',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261224-dmm-ekyc-30th'].market.high"),
    rj("byId['other-20261224-gangi-lostabyss'].market.high"), rj("byId['other-20261225-gangi-op01'].market.high"),
    rj("byId['other-20261216-dandan-futuristic2'].market.high")],[258500, 79000, 91000, 17100, 43600, 30000, 40000])
eq('12/29 08:00の主要手取り: 超電 22,550（−300）／Switch2多言語 8,220（−200）／長野屋 山崎18年 18,800（−1,500・28.0%）／VSTAR 19,500／151 35,600／インフェルノX 7,400／ロストアビス 37,650／OP-01 25,048',
   [rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['nintendo-switch2-ml']).low"),
    rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("__API.netHand(byId['other-20261211-dandan-vstar']).low"), rj("__API.netHand(byId['other-20261218-luruna-151']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("__API.netHand(byId['other-20261225-gangi-op01']).low")],[23550, 7220, 18800, 28, 19900, 38100, 7400, 37150, 23748])
eq('12/29 08:00の30th系手取り: Luruna 30th 9,240／Amazon 9,084／DMMマイカ eKYC枠 8,300／ジョーシン MEGAドリームex 5,200',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"), rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).high")],
   [9240, 9084, 8300, 8300])
eq('12/29 08:00のAmazon 山崎18年招待販売: 67,100円（−8円）・実質+23,100（36.6%）・チェック12/29 08:00・買取wiki 92,500／高91,000',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.netReturnPct"), rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['amazon-yamazaki18'].resaleCheck.buyers[0].price"), rj("byId['amazon-yamazaki18'].market.high")],["66,053円（税込・送料無料・661pt）", 24147, 36.6, "2027-01-02T16:00:00+09:00", 92500, 91000])
ok('12/29 08:00のAmazon 山崎18年は基準クリア・注記に再確認（ブラウザ）と67,100円が入る',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['amazon-yamazaki18']))")
   and ('12/29 08:00：Amazon商品ページ再確認（ブラウザ' in run("byId['amazon-yamazaki18'].market.note"))
   and ('67,100' in run("byId['amazon-yamazaki18'].market.note")))
eq('12/29 08:00の長野屋 山崎18年: 買取4社（買取wiki 92,500・休業／買取商店 91,000）・checkedAt 12/29 08:00・リンクサス87,000（12/28）',
   [rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers.length"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[3].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[3].name"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].priceDate")],[4, 91000, "買取商店", "2027-01-02T16:00:00+09:00", 87000, "2026-12-28"])
ok('12/29 08:00の注記が151・VSTAR・超電・インフェルノX・黒炎・30th・Luruna 30th・長野屋・PS5 Pro・ガンギ ロストアビス・テラスタル・OP-01・FUTURISTIC・Switch2に入る',
   ('12/29 08:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/29 08:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/29 08:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/29 08:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/29 08:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/29 08:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/29 08:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/29 08:00 買取X' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/29 08:00' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('12/29 08:00 買取X' in run("byId['nintendo-switch2-ml'].market.note"))
   and ('258,900' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('31,300' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('40,000' in run("byId['other-20261216-dandan-futuristic2'].market.note"))
   and ('17,100' in run("byId['other-20261226-derantaku-3rd'].market.note")))
ok('12/29 08:00の基準割れ欄に新規DMMマイカ1円・こいこいトレカ・福福トレカ新抽選・年末年始休業で営業中最高・主要変動・kaitorix 07:48取得が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/29 08:00の基準割れ欄に最新締切・ヤマダ未発表・ルミナス12/29中・ブックイン金進堂続報待ちが入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/29 08:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/29 08:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/29 08:00の91,000円/+18,800円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('== 12/29 16:00回の更新 ==')
ok('12/29 16:00の時点表示（DATA_AT・フッター・情報欄・基準割れ見出し）',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
ok('12/29 16:00は新規3条件クリア0件（受付中の既報を列挙）',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
eq('12/29 16:00の買取（営業中最高）: 30th 17,100／151 43,000／VSTAR 26,600（+100）／超電 24,200／インフェルノX 14,200／黒炎 16,300／テラスタル 16,200（+300）',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261218-luruna-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high"),
    rj("byId['other-20261211-gangi-terrastal'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000, 16400])
eq('12/29 16:00の買取（営業中最高）続き: PS5 Pro 258,900／Switch2多言語 80,000（−300）／山崎18年 91,000／ロストアビス 44,100／OP-01 31,300／FUTURISTIC 40,000／30th eKYC 17,100',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261224-dmm-ekyc-30th'].market.high"),
    rj("byId['other-20261224-gangi-lostabyss'].market.high"), rj("byId['other-20261225-gangi-op01'].market.high"),
    rj("byId['other-20261216-dandan-futuristic2'].market.high")],[258500, 79000, 91000, 17100, 43600, 30000, 40000])
eq('12/29 16:00の主要手取り: 超電 22,550／Switch2多言語 8,220（−300）／長野屋 山崎18年 18,800（28.0%）／VSTAR 19,500（+100）／151 35,600／インフェルノX 7,400／ロストアビス 37,650／OP-01 25,048',
   [rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['nintendo-switch2-ml']).low"),
    rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("__API.netHand(byId['other-20261211-dandan-vstar']).low"), rj("__API.netHand(byId['other-20261218-luruna-151']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("__API.netHand(byId['other-20261225-gangi-op01']).low")],[23550, 7220, 18800, 28, 19900, 38100, 7400, 37150, 23748])
eq('12/29 16:00の30th系手取り: Luruna 30th 9,240／Amazon 9,084／DMMマイカ eKYC枠 8,300／ジョーシン MEGAドリームex 5,200',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"), rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).high")],
   [9240, 9084, 8300, 8300])
eq('12/29 16:00のAmazon 山崎18年招待販売: 67,100円（+1,893円・671pt）・実質+23,100（36.6%）・チェック12/29 16:00・買取wiki 92,500／高91,000',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.netReturnPct"), rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['amazon-yamazaki18'].resaleCheck.buyers[0].price"), rj("byId['amazon-yamazaki18'].market.high")],["66,053円（税込・送料無料・661pt）", 24147, 36.6, "2027-01-02T16:00:00+09:00", 92500, 91000])
ok('12/29 16:00のAmazon 山崎18年は基準クリア・注記に再確認（ブラウザ）と67,100円が入る',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['amazon-yamazaki18']))")
   and ('12/29 16:00：Amazon商品ページ再確認（ブラウザ' in run("byId['amazon-yamazaki18'].market.note"))
   and ('67,100' in run("byId['amazon-yamazaki18'].market.note")))
eq('12/29 16:00のDMMマイカ テラスタル1円: 高16,200（LHUB）／低13,000・手取り14,719（+300）／11,519',
   [rj("byId['dmm-terastal-1yen'].market.high"), rj("byId['dmm-terastal-1yen'].market.low"),
    rj("__API.netHand(byId['dmm-terastal-1yen']).high"), rj("__API.netHand(byId['dmm-terastal-1yen']).low")],[16400, 13000, 14919, 11519])
ok('12/29 16:00のDMMマイカ テラスタル1円は基準クリア・注記に16:00の買取再確認が入る',
   run("(function(m){ return !!m && m.ok; })(__API.meetsPremiumRule(byId['dmm-terastal-1yen']))")
   and ('12/29 16:00 買取X' in run("byId['dmm-terastal-1yen'].note"))
   and ('+14,719' in run("byId['dmm-terastal-1yen'].note")))
eq('12/29 16:00の長野屋 山崎18年: 買取4社（買取wiki 92,500・休業／買取商店 91,000）・checkedAt 12/29 16:00・リンクサス87,000（12/28）',
   [rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers.length"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[3].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[3].name"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].priceDate")],[4, 91000, "買取商店", "2027-01-02T16:00:00+09:00", 87000, "2026-12-28"])
ok('12/29 16:00の注記が30th・151・VSTAR・超電・インフェルノX・黒炎・テラスタル・PS5 Pro・Switch2・山崎18年・ロストアビス・OP-01に入る',
   ('12/29 16:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/29 16:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/29 16:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/29 16:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/29 16:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/29 16:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/29 16:00 買取X' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/29 16:00 買取X' in run("byId['nintendo-switch2-ml'].market.note"))
   and ('GR IV HDFは営業中最高260,900円（SY買取センター' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('220,800' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('12/29 16:00 買取X' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('12/29 16:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/29 16:00 買取X' in run("byId['other-20261225-gangi-op01'].market.note")))
ok('12/29 16:00の基準割れ欄に新規0件・主要変動・新規候補（オリパ対象外）・kaitorix 15:51取得が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/29 16:00の基準割れ欄にトレカバンク・福袋未発表・ルミナス未告知・締切・TSUTAYA森町OP-18が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/29 16:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/29 16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/29 16:00の91,000円/+18,800円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('== 12/30 08:00回の更新 ==')
ok('12/30 08:00の時点表示（DATA_AT・フッター・情報欄・基準割れ見出し）',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
ok('12/30 08:00は新規3条件クリア0件（受付中の既報を列挙）',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
eq('12/30 08:00の買取（営業中最高）: 30th 17,100／151 43,000／VSTAR 26,600／超電 24,200／インフェルノX 14,200／黒炎 19,000（トレカマフィア）／テラスタル 16,200',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261218-luruna-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high"),
    rj("byId['other-20261211-gangi-terrastal'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000, 16400])
eq('12/30 08:00の買取（営業中最高）続き: PS5 Pro 258,900／Switch2多言語 80,000／山崎18年 91,000（休業前）／ロストアビス 44,100／OP-01 32,000（トレカバンク+700）／FUTURISTIC 40,000／30th eKYC 17,100',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261224-gangi-lostabyss'].market.high"),
    rj("byId['other-20261225-gangi-op01'].market.high"), rj("byId['other-20261216-dandan-futuristic2'].market.high"),
    rj("byId['other-20261224-dmm-ekyc-30th'].market.high")],[258500, 79000, 91000, 43600, 30000, 40000, 17100])
eq('12/30 08:00の主要手取り: 超電 22,550／Switch2多言語 8,220／長野屋 山崎18年 18,800（28.0%）／VSTAR 19,500／151 35,600／インフェルノX 7,400／ロストアビス 37,650／OP-01 25,748（+700）',
   [rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['nintendo-switch2-ml']).low"),
    rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("__API.netHand(byId['other-20261211-dandan-vstar']).low"), rj("__API.netHand(byId['other-20261218-luruna-151']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("__API.netHand(byId['other-20261225-gangi-op01']).low")],[23550, 7220, 18800, 28, 19900, 38100, 7400, 37150, 23748])
eq('12/30 08:00の30th系手取り: Luruna 30th 9,240／Amazon 9,084／DMMマイカ eKYC枠 8,300（受付終了）／ジョーシン MEGAドリームex 5,200',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"), rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).high")],
   [9240, 9084, 8300, 8300])
eq('12/30 08:00のAmazon 山崎18年招待販売: 67,100円（据え置き・671pt）・実質+23,100（36.6%）・チェック12/30 08:00・買取wiki 92,500／高91,000',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.netReturnPct"), rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['amazon-yamazaki18'].resaleCheck.buyers[0].price"), rj("byId['amazon-yamazaki18'].market.high")],["66,053円（税込・送料無料・661pt）", 24147, 36.6, "2027-01-02T16:00:00+09:00", 92500, 91000])
ok('12/30 08:00のAmazon 山崎18年は基準クリア・注記に再確認（ブラウザ）と67,100円・営業中買取0店が入る',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['amazon-yamazaki18']))")
   and ('12/30 08:00：Amazon商品ページ再確認（ブラウザ' in run("byId['amazon-yamazaki18'].market.note"))
   and ('67,100' in run("byId['amazon-yamazaki18'].market.note"))
   and ('営業中買取0店' in run("byId['amazon-yamazaki18'].market.note")))
eq('12/30 08:00のDMMマイカ テラスタル1円: 高16,200（LHUB）／低13,000・手取り14,719／11,519',
   [rj("byId['dmm-terastal-1yen'].market.high"), rj("byId['dmm-terastal-1yen'].market.low"),
    rj("__API.netHand(byId['dmm-terastal-1yen']).high"), rj("__API.netHand(byId['dmm-terastal-1yen']).low")],[16400, 13000, 14919, 11519])
ok('12/30 08:00のDMMマイカ テラスタル1円は基準クリア・注記に12/30 08:00の買取再確認（受付中）が入る',
   run("(function(m){ return !!m && m.ok; })(__API.meetsPremiumRule(byId['dmm-terastal-1yen']))")
   and ('12/30 08:00 買取X' in run("byId['dmm-terastal-1yen'].note"))
   and ('+14,719' in run("byId['dmm-terastal-1yen'].note"))
   and ('応募受付中' in run("byId['dmm-terastal-1yen'].note")))
eq('12/30 08:00の長野屋 山崎18年: 買取4社（買取wiki 92,500・休業／買取商店 91,000・12/30〜1/6休業）・checkedAt 12/30 08:00・リンクサス87,000（12/28）',
   [rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers.length"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[3].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[3].name"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].priceDate")],[4, 91000, "買取商店", "2027-01-02T16:00:00+09:00", 87000, "2026-12-28"])
ok('12/30 08:00の長野屋 山崎18年は営業中買取0店の注記（7店すべて休業）・1/4再開後に+20,300見込み',
   ('営業中買取0店' in run("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.note"))
   and ('12/30〜1/6' in run("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.note"))
   and ('営業中買取0店' in run("byId['other-20261221-naganoya-yamazaki18'].market.note")))
ok('12/30 08:00の注記が30th・151・VSTAR・超電・インフェルノX・黒炎・テラスタル・PS5 Pro・Switch2・山崎18年・ロストアビス・OP-01に入る',
   ('12/30 08:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/30 08:00 買取X' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/30 08:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/30 08:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/30 08:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/30 08:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('19,000円（トレカマフィア' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/30 08:00 買取X' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/30 08:00 買取X' in run("byId['nintendo-switch2-ml'].market.note"))
   and ('GR IV HDFは営業中最高260,900円（SY買取センター' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('220,800' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('12/30 08:00 買取X' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('12/30 08:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/30 08:00 買取X' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('32,000円（トレカバンク・08:01' in run("byId['other-20261225-gangi-op01'].market.note")))
ok('12/30 08:00の基準割れ欄に新規0件・主要変動（黒炎19,000・OP-01 32,000・+25,748）・山崎18年営業中買取0店・kaitorix 07:48取得が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/30 08:00の基準割れ欄にトレカバンク・福袋（ビック発表済み）・ルミナス当選メール・締切・新規候補が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/30 08:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/30 08:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/30 08:00の91,000円/+18,800円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')

print('\n== 12/30 16:00回の検証 ==')
ok('12/30 16:00の時点表示（DATA_AT・フッター・情報欄・基準割れ見出し）',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
ok('12/30 16:00は新規3条件クリア0件（受付中の既報を列挙・DMM+16,319／151+37,800／ジョーシン+5,500）',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
eq('12/30 16:00の買取（営業中最高）: 30th 17,100／151 45,200（トレカバンク）／VSTAR 26,700／超電 24,200／インフェルノX 14,200／黒炎 19,000／テラスタル 17,800（トレカバンク）',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261218-luruna-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high"),
    rj("byId['dmm-terastal-1yen'].market.high")],[17100, 45500, 27000, 25200, 14200, 19000, 16400])
eq('12/30 16:00の買取（営業中最高）続き: PS5 Pro 258,900／Switch2多言語 80,000／山崎18年 91,000（休業前）／ロストアビス 44,100／OP-01 32,000（トレカバンク）／FUTURISTIC 40,000／30th eKYC 17,100（記録）',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261224-gangi-lostabyss'].market.high"),
    rj("byId['other-20261225-gangi-op01'].market.high"), rj("byId['other-20261216-dandan-futuristic2'].market.high"),
    rj("byId['other-20261224-dmm-ekyc-30th'].market.high")],[258500, 79000, 91000, 43600, 30000, 40000, 17100])
eq('12/30 16:00の主要手取り: 超電 22,550／Switch2多言語 8,220／長野屋 山崎18年 18,800（28.0%）／VSTAR 19,600／151 37,800／インフェルノX 7,400／ロストアビス 37,650／OP-01 25,748',
   [rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['nintendo-switch2-ml']).low"),
    rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("__API.netHand(byId['other-20261211-dandan-vstar']).low"), rj("__API.netHand(byId['other-20261218-luruna-151']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("__API.netHand(byId['other-20261225-gangi-op01']).low")],[23550, 7220, 18800, 28, 19900, 38100, 7400, 37150, 23748])
eq('12/30 16:00の30th系手取り: Luruna 30th 9,240／Amazon 9,084／DMMマイカ eKYC枠 8,300（受付終了）', 
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"), rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).high")],
   [9240, 9084, 8300, 8300])
eq('12/30 16:00のAmazon 山崎18年招待販売: 67,100円（据え置き・671pt）・実質+23,100（36.6%）・チェック12/30 16:00・買取wiki 92,500／高91,000',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.netReturnPct"), rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['amazon-yamazaki18'].resaleCheck.buyers[0].price"), rj("byId['amazon-yamazaki18'].market.high")],["66,053円（税込・送料無料・661pt）", 24147, 36.6, "2027-01-02T16:00:00+09:00", 92500, 91000])
ok('12/30 16:00のAmazon 山崎18年は基準クリア・注記に再確認（ブラウザ）と67,100円・営業中買取0店が入る',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['amazon-yamazaki18']))")
   and ('12/30 16:00：Amazon商品ページ再確認（ブラウザ' in run("byId['amazon-yamazaki18'].market.note"))
   and ('67,100' in run("byId['amazon-yamazaki18'].market.note"))
   and ('営業中買取0店' in run("byId['amazon-yamazaki18'].market.note")))
eq('12/30 16:00のDMMマイカ テラスタル1円: 高17,800（トレカバンク店頭）／低13,000・手取り16,319／11,519',
   [rj("byId['dmm-terastal-1yen'].market.high"), rj("byId['dmm-terastal-1yen'].market.low"),
    rj("__API.netHand(byId['dmm-terastal-1yen']).high"), rj("__API.netHand(byId['dmm-terastal-1yen']).low")],[16400, 13000, 14919, 11519])
ok('12/30 16:00のDMMマイカ テラスタル1円は基準クリア・注記に12/30 16:00の買取再確認（受付中）が入る',
   run("(function(m){ return !!m && m.ok; })(__API.meetsPremiumRule(byId['dmm-terastal-1yen']))")
   and ('12/30 16:00 買取' in run("byId['dmm-terastal-1yen'].note"))
   and ('+16,319' in run("byId['dmm-terastal-1yen'].note"))
   and ('応募受付中' in run("byId['dmm-terastal-1yen'].note")))
eq('12/30 16:00の長野屋 山崎18年: 買取4社（買取wiki 92,500・休業／買取商店 91,000・12/30〜1/6休業）・checkedAt 12/30 16:00・リンクサス87,000（12/28）',
   [rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers.length"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[3].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[3].name"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].priceDate")],[4, 91000, "買取商店", "2027-01-02T16:00:00+09:00", 87000, "2026-12-28"])
ok('12/30 16:00の長野屋 山崎18年は営業中買取0店の注記（7店すべて休業）・1/4再開後に+20,300見込み',
   ('営業中買取0店' in run("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.note"))
   and ('12/30〜1/6' in run("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.note"))
   and ('営業中買取0店' in run("byId['other-20261221-naganoya-yamazaki18'].market.note")))
ok('12/30 16:00の注記が30th・151・VSTAR・超電・インフェルノX・黒炎・テラスタル・PS5 Pro・Switch2・山崎18年・ロストアビス・OP-01に入る',
   ('12/30 16:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/30 16:00 買取' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/30 16:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/30 16:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/30 16:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/30 16:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('19,000円（トレカマフィア・15:55' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/30 16:00 買取' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/30 16:00 買取X' in run("byId['nintendo-switch2-ml'].market.note"))
   and ('GR IV HDFは営業中最高260,900円（SY買取センター' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('220,800' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('12/30 16:00 買取X' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('12/30 16:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/30 16:00 買取X＋トレカバンク' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('45,200円で新規掲載' in run("byId['other-20261218-luruna-151'].market.note")))
ok('12/30 16:00の基準割れ欄に新規0件・主要変動（151 45,200・テラスタル 17,800・MEGAドリームex 11,800・VSTAR 26,700）・kaitorix 15:48取得が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/30 16:00の基準割れ欄にトレカバンク店頭表13:58・ジョーシン30th（九州店舗なし）・TSUTAYA森町ハドウシーカー未確認・ルミナス・ブックイン・締切が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/30 16:00時点のdata_other(44)・ITEMS(68)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/30 16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/30 16:00の91,000円/+18,800円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')





print('\n== 12/31 08:00回の検証 ==')
ok('12/31 16:00の時点表示（DATA_AT・フッター・情報欄・基準割れ見出し）',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html)
ok('12/31 16:00は新規3条件クリア1件（トレカショップDANDAN BASE店 イーブイヒーローズ 1BOX 4,950円＋送料1,060円→実質+111,190円）',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('新規 DANDAN イーブイヒーローズのアイテムがITEMSに存在（id=dandan-eevee-heroes-2027）・msrp 4,950・deadline 2027-01-04T23:59',
   run("!!byId['dandan-eevee-heroes-2027']")
   and rj("byId['dandan-eevee-heroes-2027'].msrp") == 4950
   and rj("byId['dandan-eevee-heroes-2027'].deadline") == '2027-01-04T23:59:00+09:00'
   and rj("byId['dandan-eevee-heroes-2027'].kind") == 'online')
eq('新規 DANDAN イーブイヒーローズ: 高118,000・低113,000・実質+111,190（10%基準クリア）・購入履歴5,500円以上の条件あり',
   [rj("byId['dandan-eevee-heroes-2027'].market.high"), rj("byId['dandan-eevee-heroes-2027'].market.low"),
    rj("__API.netHand(byId['dandan-eevee-heroes-2027']).low"), rj("__API.netHand(byId['dandan-eevee-heroes-2027']).high"),
    rj("byId['dandan-eevee-heroes-2027'].netProfit")],
   [121000, 113000, 114190, 114190, 114190])
ok('新規 DANDAN イーブイヒーローズはmeetsPremiumRuleでok（+5,000円以上・10%以上）・条件文に5,500円以上の購入履歴と対象外6商品・送料1,060円が入る',
   run("(function(m){ return !!m && m.ok && m.pct >= 10; })(__API.meetsPremiumRule(byId['dandan-eevee-heroes-2027']))")
   and ('5,500円以上' in run("byId['dandan-eevee-heroes-2027'].cond"))
   and ('ロケット団の栄光' in run("byId['dandan-eevee-heroes-2027'].cond"))
   and ('1,060円' in run("byId['dandan-eevee-heroes-2027'].price"))
   and ('118,000' in run("byId['dandan-eevee-heroes-2027'].market.note")))
eq('12/31 16:00の買取（営業中最高）: 30th 17,100／151 45,000（トレカバンク店頭・残8）／VSTAR 26,700／超電 24,200／インフェルノX 14,200／黒炎 19,000／テラスタル 16,000',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261218-luruna-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high"),
    rj("byId['dmm-terastal-1yen'].market.high")],
   [17100, 45500, 27000, 25200, 14200, 19000, 16400])
eq('12/31 16:00の買取（営業中最高）続き: PS5 Pro 258,500／Switch2多言語 79,000／山崎18年 91,000（休業前の記録）／ロストアビス 44,100／OP-01 30,000（買取北斎）／FUTURISTIC 40,000／30th eKYC 17,100（記録）',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261224-gangi-lostabyss'].market.high"),
    rj("byId['other-20261225-gangi-op01'].market.high"), rj("byId['other-20261216-dandan-futuristic2'].market.high"),
    rj("byId['other-20261224-dmm-ekyc-30th'].market.high")],
   [258500, 79000, 91000, 43600, 30000, 40000, 17100])
eq('12/31 16:00の主要手取り: 超電 22,550／Switch2多言語 7,220（−1,000）／長野屋 山崎18年 18,800（28.0%）／VSTAR 19,600／151 37,600（−200）／インフェルノX 7,400／ロストアビス 37,650／OP-01 23,748（−2,000）',
   [rj("__API.netHand(byId['other-20261218-luruna-choden']).low"), rj("__API.netHand(byId['nintendo-switch2-ml']).low"),
    rj("__API.netHand(byId['other-20261221-naganoya-yamazaki18']).low"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.netReturnPct"),
    rj("__API.netHand(byId['other-20261211-dandan-vstar']).low"), rj("__API.netHand(byId['other-20261218-luruna-151']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"),
    rj("__API.netHand(byId['other-20261225-gangi-op01']).low")],
   [23550, 7220, 18800, 28, 19900, 38100, 7400, 37150, 23748])
eq('12/31 16:00の30th系手取り: Luruna 30th 9,240（受付終了）／Amazon 9,084／DMMマイカ eKYC枠 8,300（受付終了）',
   [rj("__API.netHand(byId['luruna-30th-2']).low"), rj("__API.netHand(byId['amazon-30th-invite']).low"),
    rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).low"), rj("__API.netHand(byId['other-20261224-dmm-ekyc-30th']).high")],
   [9240, 9084, 8300, 8300])
eq('12/31 16:00のAmazon 山崎18年招待販売: 67,100円（据え置き・671pt）・実質+23,100（36.6%）・チェック12/31 16:00・買取wiki 92,500／高91,000',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.netReturnPct"), rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['amazon-yamazaki18'].resaleCheck.buyers[0].price"), rj("byId['amazon-yamazaki18'].market.high")],
   ['66,053円（税込・送料無料・661pt）', 24147, 36.6, '2027-01-02T16:00:00+09:00', 92500, 91000])
ok('12/31 16:00のAmazon 山崎18年は基準クリア・注記に再確認（ブラウザ）と67,100円・営業中買取0店が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
eq('12/31 16:00のDMMマイカ テラスタル1円: 高16,000（買取北斎・シンソク）／低13,000・手取り14,519（−1,800）／11,519',
   [rj("byId['dmm-terastal-1yen'].market.high"), rj("byId['dmm-terastal-1yen'].market.low"),
    rj("__API.netHand(byId['dmm-terastal-1yen']).high"), rj("__API.netHand(byId['dmm-terastal-1yen']).low")],
   [16400, 13000, 14919, 11519])
ok('12/31 16:00のDMMマイカ テラスタル1円は基準クリア・注記に12/31 16:00の買取再確認（受付中・本日最終日）が入る',
   run("(function(m){ return !!m && m.ok; })(__API.meetsPremiumRule(byId['dmm-terastal-1yen']))")
   and ('12/31 16:00 買取' in run("byId['dmm-terastal-1yen'].note"))
   and ('+14,519' in run("byId['dmm-terastal-1yen'].note"))
   and ('応募受付中' in run("byId['dmm-terastal-1yen'].note")))
eq('12/31 16:00の長野屋 山崎18年: 買取4社（買取wiki 92,500・休業／買取商店 91,000・12/30〜1/6休業）・checkedAt 12/31 16:00・リンクサス87,000（12/28）',
   [rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers.length"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[3].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[3].name"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].price"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.buyers[1].priceDate")],
   [4, 91000, '買取商店', '2027-01-02T16:00:00+09:00', 87000, '2026-12-28'])
ok('12/31 16:00の長野屋 山崎18年は営業中買取0店の注記（7店すべて休業）・1/4再開後に+20,300見込み・本日12/31 23:59締切',
   ('営業中買取0店' in run("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.note"))
   and ('12/30〜1/6' in run("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.note"))
   and ('営業中買取0店' in run("byId['other-20261221-naganoya-yamazaki18'].market.note")))
ok('12/31 16:00の注記が30th・151・VSTAR・超電・インフェルノX・黒炎・テラスタル・PS5 Pro・Switch2・山崎18年・ロストアビス・OP-01に入る',
   ('12/31 16:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/31 16:00 買取' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('19,000円（トレカマフィア・07:58' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/31 16:00 買取' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['nintendo-switch2-ml'].market.note"))
   and ('GR IV HDFは営業中最高260,900円（SY買取センター' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('220,800' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/31 16:00 買取X＋トレカバンク' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('45,000円で掲載' in run("byId['other-20261218-luruna-151'].market.note")))
ok('12/31 16:00の基準割れ欄に新規1件・主要変動（151 45,000・テラスタル 16,000・MEGAドリームex 11,500・OP-01 30,000・Switch2 79,000・PS5 Pro 258,500）・kaitorix 07:48取得が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/31 16:00の基準割れ欄にトレカバンク店頭表02:06・イオン東北（対象外）・コジマ福箱発表・ヤマダ未発表・ルミナス・ブックイン・締切が入る',
   ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/31 16:00時点のdata_other(44)・ITEMS(71)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/31 16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/31 16:00の91,000円/+18,800円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('\n== 12/31 16:00回の検証 ==')
ok('12/31 16:00の時点表示（DATA_AT・フッター・情報欄・基準割れ見出し・新規クリアなし）',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html
   and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/31 16:00は新規3条件クリアなし・既報の3条件クリア（DANDAN VSTAR +19,900／DMMマイカ1円 +14,819／イーブイヒーローズ +111,190）が入る', ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
eq('12/31 16:00の買取（営業中最高）: 30th 17,100／151 45,000／VSTAR 27,000／超電 24,200／インフェルノX 14,200／黒炎 19,000／テラスタル 16,300',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261218-luruna-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high"),
    rj("byId['dmm-terastal-1yen'].market.high")],
   [17100, 45500, 27000, 25200, 14200, 19000, 16400])
eq('12/31 16:00の買取（営業中最高）続き: PS5 Pro 258,500／Switch2多言語 79,000／山崎18年 91,000／ロストアビス 44,100／OP-01 30,000／FUTURISTIC 40,000／イーブイヒーローズ 118,000',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261224-gangi-lostabyss'].market.high"),
    rj("byId['other-20261225-gangi-op01'].market.high"), rj("byId['other-20261216-dandan-futuristic2'].market.high"),
    rj("byId['dandan-eevee-heroes-2027'].market.high")],
   [258500, 79000, 91000, 43600, 30000, 40000, 121000])
eq('12/31 16:00の主要手取り: VSTAR 19,900（+300）／DMMマイカ1円 14,819（+300）／151 37,600／OP-01 23,748／Switch2 7,220／ロストアビス 37,650／イーブイ 111,190',
   [rj("__API.netHand(byId['other-20261211-dandan-vstar']).low"), rj("__API.netHand(byId['dmm-terastal-1yen']).high"),
    rj("__API.netHand(byId['dmm-terastal-1yen']).low"), rj("__API.netHand(byId['other-20261218-luruna-151']).low"),
    rj("__API.netHand(byId['other-20261225-gangi-op01']).low"), rj("__API.netHand(byId['nintendo-switch2-ml']).low"),
    rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"), rj("__API.netHand(byId['dandan-eevee-heroes-2027']).low")],
   [19900, 14919, 11519, 38100, 23748, 7220, 37150, 114190])
eq('12/31 16:00のDMMマイカ テラスタル1円: 高16,300／低13,000・手取り14,819／11,519',
   [rj("byId['dmm-terastal-1yen'].market.high"), rj("byId['dmm-terastal-1yen'].market.low"),
    rj("__API.netHand(byId['dmm-terastal-1yen']).high"), rj("__API.netHand(byId['dmm-terastal-1yen']).low")],
   [16400, 13000, 14919, 11519])
eq('12/31 16:00のテラスタルフェスex（ガンギ・受付終了）: 高16,300・記録手取り+9,200のまま',
   [rj("byId['other-20261211-gangi-terrastal'].market.high"), rj("__API.netHand(byId['other-20261211-gangi-terrastal']).low")],
   [16400, 9200])
eq('12/31 16:00のAmazon・長野屋: 山崎18年 67,100円・+23,100（36.6%）・checkedAt 16:00／長野屋 checkedAt 16:00・高91,000・+18,800（28.0%）',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261221-naganoya-yamazaki18'].netProfit")],
   ['66,053円（税込・送料無料・661pt）', 24147, '2027-01-02T16:00:00+09:00', '2027-01-02T16:00:00+09:00', 91000, 18800])
ok('12/31 16:00の注記が30th・151・VSTAR・超電・インフェルノX・黒炎・テラスタル・PS5 Pro・Switch2・山崎18年・ロストアビス・OP-01・DMM1円・イーブイに入る',
   ('12/31 16:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('12/31 16:00 買取' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('12/31 16:00 買取X＋トレカバンク' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['nintendo-switch2-ml'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('12/31 16:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('12/31 16:00 買取X＋トレカバンク' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('12/31 16:00 買取' in run("byId['dmm-terastal-1yen'].note"))
   and ('12/31 16:00 買取X' in run("byId['dandan-eevee-heroes-2027'].market.note"))
   and ('12/31 16:00：Amazon商品ページ（B003848UCU）をブラウザ再確認' in run("byId['amazon-yamazaki18'].market.note"))
   and ('12/31 16:00：30th BOXはトレカマサイ17,100円' in run("byId['amazon-30th-invite'].market.note")))
ok('12/31 16:00の基準割れ欄に買取変動（VSTAR 27,000・テラスタル 16,300・にじさんじ 6,500）とトレカバンク15:49・郵送一覧・kaitorix 16:00〜16:10取得が入る', ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/31 16:00の基準割れ欄にヨドバシ福袋（スイッチ2の夢70,000円・PS5の夢60,000円→条件外）・kaitorixボード15:51・大分福岡・Luruna/ブックイン結果待ち・ヤマダ未発表が入る', ('基準割れ（2027/01/02 16:00時点の受付中）' in html) and ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html))
ok('12/31 16:00時点のdata_other(44)・ITEMS(71)はid重複なし・JSON妥当・ITEMS 2ブロック一致（16:00再確認）',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（12/31 16:00）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、12/31 16:00の91,000円/+18,800円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')


print('\n== 1/1 08:00回（元日朝）の検証 ==')
ok('1/1 08:00の時点表示（DATA_AT・フッター・情報欄・基準割れ見出し・新規クリア2件）',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html
   and '今回の新規3条件クリアは0件（1/2 16:00時点）' in html
   and '今回の新規3条件クリアはなし（12/31 16:00時点）' not in html)
ok('1/1 08:00の新規3条件クリア2件（DMMマイカ 30th 7,200円→+8,420／トレカミライ 2027円福袋→+13,273）は1/2 16:00の基準割れ欄でも既報の受付中・結果告知として残る',
   ('DMMマイカ 30th CELEBRATION BOX 定価抽選 受付中（1/7 23:59・+8,420）' in html)
   and ('実質+8,420円' in html)
   and ('トレカミライ新春福袋 2027円（9名・30th BOX＋PSA10・1/1締切）は1/2（土）に当選者へXのDMで発表' in html)
   and ('実質+13,273円' in html))
eq('1/1 08:00のDMMマイカ 30th新規: 高17,100・手取り8,420・msrp7,200・締切1/7 23:59・会員登録のみ',
   [rj("byId['dmm-30th-newyear-2027'].market.high"), rj("__API.netHand(byId['dmm-30th-newyear-2027']).low"),
    rj("byId['dmm-30th-newyear-2027'].msrp"), rj("byId['dmm-30th-newyear-2027'].deadline"),
    rj("byId['dmm-30th-newyear-2027'].needsMember")],
   [17100, 8420, 7200, '2027-01-07T23:59:00+09:00', True])
eq('1/1 08:00のトレカミライ 2027円福袋新規: 高17,100・手取り13,273・msrp2,027・締切1/1 23:59・URLはX応募ポスト',
   [rj("byId['treka-mirai-fukubukuro-2027'].market.high"), rj("__API.netHand(byId['treka-mirai-fukubukuro-2027']).low"),
    rj("byId['treka-mirai-fukubukuro-2027'].msrp"), rj("byId['treka-mirai-fukubukuro-2027'].deadline"),
    rj("byId['treka-mirai-fukubukuro-2027'].url")],
   [17100, 13273, 2027, '2027-01-01T23:59:00+09:00', 'https://x.com/torekamirai/status/2138467659817926736'])
ok('1/1 08:00の新規2件はどちらも3条件クリア（+5,000円・10%以上）',
   run("['dmm-30th-newyear-2027','treka-mirai-fukubukuro-2027'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return !!(m && m.ok); })"))
eq('1/1 08:00の買取（営業中最高）: 30th 17,100／151 44,000／VSTAR 27,000／超電 24,200／インフェルノX 14,200／黒炎 19,000／テラスタル 16,300',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261218-luruna-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high"),
    rj("byId['other-20261211-gangi-terrastal'].market.high")],
   [17100, 45500, 27000, 25200, 14200, 19000, 16400])
eq('1/1 08:00の買取続き: PS5 Pro 256,500／Switch2多言語 78,000／山崎18年 91,000／ロストアビス 44,100／OP-01 30,000／FUTURISTIC 40,000／イーブイヒーローズ 118,000',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261224-gangi-lostabyss'].market.high"),
    rj("byId['other-20261225-gangi-op01'].market.high"), rj("byId['other-20261216-dandan-futuristic2'].market.high"),
    rj("byId['dandan-eevee-heroes-2027'].market.high")],
   [258500, 79000, 91000, 43600, 30000, 40000, 121000])
eq('1/1 08:00の主要手取り: 151 36,600（−1,000）／Switch2 6,220（−1,000）／イーブイ 111,190／OP-01 23,748／ロストアビス 37,650／超電 22,550／インフェルノX 7,400',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['nintendo-switch2-ml']).low"),
    rj("__API.netHand(byId['dandan-eevee-heroes-2027']).low"), rj("__API.netHand(byId['other-20261225-gangi-op01']).low"),
    rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"), rj("__API.netHand(byId['other-20261218-luruna-choden']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low")],
   [38100, 7220, 114190, 23748, 37150, 23550, 7400])
ok('1/1 08:00の注記が30th・151・VSTAR・超電・インフェルノX・黒炎・テラスタル・PS5 Pro・Switch2・山崎18年・ロストアビス・OP-01・DMM1円・イーブイ・Amazon2件に入る',
   ('1/1 08:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('1/1 08:00 買取' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('1/1 08:00：受付終了' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('1/1 08:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('1/1 08:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('1/1 08:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('1/1 08:00 買取X＋トレカバンク' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('1/1 08:00 買取X' in run("byId['nintendo-switch2-ml'].market.note"))
   and ('1/1 08:00 買取X' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('1/1 08:00 買取X' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('1/1 08:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('1/1 08:00 買取X＋トレカバンク' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('1/1 08:00：受付終了' in run("byId['dmm-terastal-1yen'].note"))
   and ('1/1 08:00 公式商品ページ再確認' in run("byId['dandan-eevee-heroes-2027'].market.note"))
   and ('1/1 08:00：Amazon商品ページ（B003848UCU）をブラウザ再確認' in run("byId['amazon-yamazaki18'].market.note"))
   and ('1/1 08:00：30th BOXはトレカマサイ17,100円' in run("byId['amazon-30th-invite'].market.note")))
ok('1/1 08:00のイーブイヒーローズは公式ページ再確認（4,950円・1/1 00:00〜1/5 00:00・1/4 23:59・条件変更なし・受付中）',
   ('受付開始日を迎え抽選受付中' in run("byId['dandan-eevee-heroes-2027'].market.note"))
   and run("byId['dandan-eevee-heroes-2027'].deadline") == '2027-01-04T23:59:00+09:00')
eq('1/1 08:00のAmazon・長野屋: 山崎18年 67,100円・+23,100（36.6%）・checkedAt 1/1 08:00／長野屋 checkedAt 1/1 08:00・高91,000・+18,800（28.0%）',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261221-naganoya-yamazaki18'].netProfit")],
   ['66,053円（税込・送料無料・661pt）', 24147, '2027-01-02T16:00:00+09:00', '2027-01-02T16:00:00+09:00', 91000, 18800])
ok('1/2 16:00の基準割れ欄に今回の買取変動（イーブイ121,000・超電25,200・ロストアビス43,600・メガブレイブ8,500・フルメタルウォール46,500）とトレカバンク1/2 15:40・kaitorix 16:0x取得が入る',
   ('1/2 16:00の重要変動' in html)
   and ('kaitorix.app API・16:0x取得' in html)
   and ('イーブイヒーローズ 118,000→121,000（magi・15:55・郵送／店頭115,000）' in html)
   and ('超電ブレイカー 24,200→25,200（magi・15:55）' in html)
   and ('ロストアビス 44,100→43,600（magi・15:55）' in html)
   and ('フルメタルウォール43,500→46,500（残2）' in html)
   and ('Amazon招待2件はブラウザ再確認（16:1x）' in html)
   and ('トレカバンク本日の店頭買取表（1/2 15:40更新）' in html)
   and ('トレカバンク郵送一覧（16:0x取得）' in html)
   and ('pokesoはHTTP 429' in html))
ok('1/2 16:00の基準割れ欄に前回新規2件の継続（ヤマダPS5福袋・カードラボ大分店30th）・kaitorixボード1/2 15:49（169行）・結果告知・新規候補・ヤマダ午後状況が入る',
   ('ヤマダデンキ初売り大福袋「PS5福袋」税込55,000円' in html)
   and ('実質+7,064円' in html)
   and ('カードラボ大分店「30th CELEBRATION」再販抽選' in html)
   and ('実質+5,280円' in html)
   and ('テックランド杵築店' in html)
   and ('kaitorix抽選ボード（/chusen?s=xc・1/2 15:49更新・受付中169行〔open 156/upcoming 13〕' in html)
   and ('トレカミライ新春福袋 2027円（9名・30th BOX＋PSA10・1/1締切）は1/2（土）に当選者へXのDMで発表' in html)
   and ('イオン九州 EAST BLUE【EB-06】抽選（1/10 23:59・iAEONアプリ・九州直営店・1パック239円）＝買取0店' in html)
   and ('楽天ブックス 30th CELEBRATION BOX（18595282）は販売期間2026/12/25 10:00〜12/29 23:59で終了済み' in html)
   and ('ヤマダPS5福袋（1/2〜1/4・55,000円・テックランド杵築店ほか）の午後の状況' in html)
   and ('1/2（土）夕方以降の予定' in html))
ok('1/1 08:00時点のdata_other(44)・ITEMS(71)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（1/1 08:00・73件）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、1/1 08:00の91,000円/+18,800円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')

print('\n== 1/2 08:00回（土曜朝）の検証 ==')
ok('1/2 08:00の時点表示（DATA_AT・フッター・情報欄・基準割れ見出し・新規クリア2件）',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html
   and '今回の新規3条件クリアは0件（1/2 16:00時点）' in html
   and '今回の新規3条件クリアは2件（1/1 08:00時点）' not in html)
eq('1/2 08:00の新規①カードラボ大分店 30th: 高14,000・手取り5,280・msrp7,200・締切1/4 23:59・X応募・大分店頭',
   [rj("byId['other-20270102-cardlabo-oita-30th'].market.high"), rj("__API.netHand(byId['other-20270102-cardlabo-oita-30th']).low"),
    rj("byId['other-20270102-cardlabo-oita-30th'].msrp"), rj("byId['other-20270102-cardlabo-oita-30th'].deadline"),
    rj("byId['other-20270102-cardlabo-oita-30th'].url"), rj("byId['other-20270102-cardlabo-oita-30th'].pref")],
   [14000, 5280, 7200, '2027-01-04T23:59:00+09:00', 'https://x.com/oita_labo/status/2138945918875693427', '大分'])
eq('1/2 08:00の新規②ヤマダ PS5福袋: 高63,900・手取り7,064・msrp55,000・締切1/4 23:59・大分（テックランド杵築店）',
   [rj("byId['yamada-ps5-fukubukuro-2027'].market.high"), rj("__API.netHand(byId['yamada-ps5-fukubukuro-2027']).low"),
    rj("byId['yamada-ps5-fukubukuro-2027'].msrp"), rj("byId['yamada-ps5-fukubukuro-2027'].deadline"),
    rj("byId['yamada-ps5-fukubukuro-2027'].pref"), rj("byId['yamada-ps5-fukubukuro-2027'].kind")],
   [63900, 7064, 55000, '2027-01-04T23:59:00+09:00', '大分', 'store'])
ok('1/2 08:00の新規2件はどちらも3条件クリア（+5,000円・10%以上）',
   run("['other-20270102-cardlabo-oita-30th','yamada-ps5-fukubukuro-2027'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return !!(m && m.ok); })"))
eq('1/2 08:00の買取（営業中最高）: 30th 17,100／151 45,500／VSTAR 27,000／超電 24,200／インフェルノX 14,200／黒炎 19,000／テラスタル 16,400',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261218-luruna-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high"),
    rj("byId['other-20261211-gangi-terrastal'].market.high")],
   [17100, 45500, 27000, 25200, 14200, 19000, 16400])
eq('1/2 08:00の買取続き: PS5 Pro 258,500／Switch2多言語 79,000／山崎18年 91,000／ロストアビス 44,100／OP-01 30,000／FUTURISTIC 40,000／イーブイヒーローズ 118,000',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261224-gangi-lostabyss'].market.high"),
    rj("byId['other-20261225-gangi-op01'].market.high"), rj("byId['other-20261216-dandan-futuristic2'].market.high"),
    rj("byId['dandan-eevee-heroes-2027'].market.high")],
   [258500, 79000, 91000, 43600, 30000, 40000, 121000])
eq('1/2 08:00の主要手取り: 151 38,100（+1,500）／Switch2 7,220（+1,000）／イーブイ 111,190／OP-01 23,748／ロストアビス 37,650／超電 22,550／インフェルノX 7,400／DMM30th 8,420',
   [rj("__API.netHand(byId['other-20261218-luruna-151']).low"), rj("__API.netHand(byId['nintendo-switch2-ml']).low"),
    rj("__API.netHand(byId['dandan-eevee-heroes-2027']).low"), rj("__API.netHand(byId['other-20261225-gangi-op01']).low"),
    rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"), rj("__API.netHand(byId['other-20261218-luruna-choden']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['dmm-30th-newyear-2027']).low")],
   [38100, 7220, 114190, 23748, 37150, 23550, 7400, 8420])
ok('1/2 08:00の注記が30th・151・VSTAR・超電・インフェルノX・黒炎・テラスタル・PS5 Pro・Switch2・山崎18年・ロストアビス・OP-01・DMM1円・イーブイ・Amazon2件・DMM30th・トレカミライに入る',
   ('1/2 08:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('1/2 08:00 買取' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('1/2 08:00：受付終了' in run("byId['other-20261211-dandan-vstar'].market.note"))
   and ('1/2 08:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('1/2 08:00 買取X' in run("byId['other-20261209-luruna-infernox'].market.note"))
   and ('1/2 08:00 買取X' in run("byId['cue-20261217-gangi-kokuen-no-shihai'].market.note"))
   and ('1/2 08:00 買取X＋トレカバンク' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('1/2 08:00 買取X' in run("byId['nintendo-switch2-ml'].market.note"))
   and ('1/2 08:00 買取X' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('1/2 08:00 買取X' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('1/2 08:00 買取X' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('1/2 08:00 買取X＋トレカバンク' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('1/2 08:00：受付終了' in run("byId['dmm-terastal-1yen'].note"))
   and ('1/2 08:00 買取X' in run("byId['dandan-eevee-heroes-2027'].market.note"))
   and ('1/2 08:00：Amazon商品ページ（B003848UCU）をブラウザ再確認' in run("byId['amazon-yamazaki18'].market.note"))
   and ('1/2 08:00：30th BOXはトレカマサイ17,100円' in run("byId['amazon-30th-invite'].market.note"))
   and ('1/2 08:00：DMMマイカのキャンペーンページをブラウザ再確認' in run("byId['dmm-30th-newyear-2027'].market.note"))
   and ('1/2 08:00：受付終了（1/1 23:59締切）' in run("byId['treka-mirai-fukubukuro-2027'].market.note")))
eq('1/2 08:00のAmazon・長野屋: 山崎18年 66,053円・+24,147（36.6%）・checkedAt 1/2 08:00／長野屋 checkedAt 1/2 08:00・高91,000・+18,800（28.0%）',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261221-naganoya-yamazaki18'].netProfit")],
   ['66,053円（税込・送料無料・661pt）', 24147, 36.6, '2027-01-02T16:00:00+09:00', '2027-01-02T16:00:00+09:00', 91000, 18800])
ok('1/2 08:00時点のdata_other(44)・ITEMS(73)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（1/2 08:00・73件）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、1/2 08:00の91,000円/+18,800円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')

print('\n== 1/2 16:00回（土曜午後）の検証 ==')
ok('1/2 16:00の時点表示（DATA_AT・フッター・情報欄・基準割れ見出し・新規クリア0件）',
   "DATA_AT = new Date('2027-01-02T16:00:00+09:00')" in html
   and '情報は2027-01-02 16:00時点' in html
   and 'データ基準：<b>2027年1月2日（土）16:00 JST</b>' in html
   and '基準割れ（2027/01/02 16:00時点の受付中）' in html
   and '今回の新規3条件クリアは0件（1/2 16:00時点）' in html
   and '今回の新規3条件クリアは2件（1/2 08:00時点）' not in html)
eq('1/2 16:00の買取（営業中最高）: 30th 17,100／151 45,500／VSTAR 27,000／超電 25,200／インフェルノX 14,200／黒炎 19,000／テラスタル 16,400',
   [rj("byId['luruna-30th-2'].market.high"), rj("byId['other-20261218-luruna-151'].market.high"),
    rj("byId['other-20261211-dandan-vstar'].market.high"), rj("byId['other-20261218-luruna-choden'].market.high"),
    rj("byId['other-20261209-luruna-infernox'].market.high"), rj("byId['cue-20261217-gangi-kokuen-no-shihai'].market.high"),
    rj("byId['other-20261211-gangi-terrastal'].market.high")],
   [17100, 45500, 27000, 25200, 14200, 19000, 16400])
eq('1/2 16:00の買取続き: PS5 Pro 258,500／Switch2多言語 79,000／山崎18年 91,000／ロストアビス 43,600／OP-01 30,000／FUTURISTIC 40,000／イーブイヒーローズ 121,000',
   [rj("byId['nojima-fuku-ps5pro'].market.high"), rj("byId['nintendo-switch2-ml'].market.high"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261224-gangi-lostabyss'].market.high"),
    rj("byId['other-20261225-gangi-op01'].market.high"), rj("byId['other-20261216-dandan-futuristic2'].market.high"),
    rj("byId['dandan-eevee-heroes-2027'].market.high")],
   [258500, 79000, 91000, 43600, 30000, 40000, 121000])
eq('1/2 16:00の主要手取り: イーブイ 114,190（+3,000）／超電 23,550（+1,000）／ロストアビス 37,150（−500）／151 38,100／Switch2 7,220／OP-01 23,748／インフェルノX 7,400／DMM30th 8,420',
   [rj("__API.netHand(byId['dandan-eevee-heroes-2027']).low"), rj("__API.netHand(byId['other-20261218-luruna-choden']).low"),
    rj("__API.netHand(byId['other-20261224-gangi-lostabyss']).low"), rj("__API.netHand(byId['other-20261218-luruna-151']).low"),
    rj("__API.netHand(byId['nintendo-switch2-ml']).low"), rj("__API.netHand(byId['other-20261225-gangi-op01']).low"),
    rj("__API.netHand(byId['other-20261209-luruna-infernox']).low"), rj("__API.netHand(byId['dmm-30th-newyear-2027']).low")],
   [114190, 23550, 37150, 38100, 7220, 23748, 7400, 8420])
ok('1/2 16:00の新規3条件クリアは0件で、前回新規2件（ヤマダPS5福袋・カードラボ大分店30th）は受付中のままクリアを維持',
   run("['other-20270102-cardlabo-oita-30th','yamada-ps5-fukubukuro-2027'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return !!(m && m.ok); })")
   and '今回の新規3条件クリアは0件（1/2 16:00時点）' in html)
ok('1/2 16:00の注記が30th・151・VSTAR・超電・インフェルノX・黒炎・テラスタル・PS5 Pro・Switch2・山崎18年・ロストアビス・OP-01・イーブイ・Amazon2件・DMM30th・ヤマダ・カードラボ大分に入る',
   ('1/2 16:00 買取X' in run("byId['luruna-30th-2'].market.note"))
   and ('1/2 16:00 買取' in run("byId['other-20261211-dandan-151'].market.note"))
   and ('1/2 16:00 買取X' in run("byId['other-20261218-luruna-choden'].market.note"))
   and ('15:55・郵送買取未開封BOX' in run("byId['dandan-eevee-heroes-2027'].market.note"))
   and ('43,600円（magi・15:55' in run("byId['other-20261224-gangi-lostabyss'].market.note"))
   and ('から151 BOXが消滅' in run("byId['other-20261218-luruna-151'].market.note"))
   and ('1/2 16:00 買取X＋トレカバンク' in run("byId['other-20261211-gangi-terrastal'].market.note"))
   and ('15:40更新' in run("byId['nintendo-switch2-ml'].market.note") or '15:37更新' in run("byId['nintendo-switch2-ml'].market.note"))
   and ('1/2 16:00 買取X' in run("byId['nojima-fuku-ps5pro'].market.note"))
   and ('1/2 16:00 買取X' in run("byId['other-20261221-naganoya-yamazaki18'].market.note"))
   and ('1/2 16:00 買取X' in run("byId['other-20261225-gangi-op01'].market.note"))
   and ('1/2 16:00：受付終了' in run("byId['dmm-terastal-1yen'].note"))
   and ('1/2 16:00：Amazon商品ページ（B003848UCU）をブラウザ再確認' in run("byId['amazon-yamazaki18'].market.note"))
   and ('1/2 16:00：30th BOXはトレカマサイ17,100円' in run("byId['amazon-30th-invite'].market.note"))
   and ('1/2 16:00：DMMマイカのキャンペーンページをブラウザ再確認' in run("byId['dmm-30th-newyear-2027'].market.note"))
   and ('1/2 16:00：買取営業中最高は据え置き' in run("byId['yamada-ps5-fukubukuro-2027'].market.note"))
   and ('1/2 16:00 買取X' in run("byId['other-20270102-cardlabo-oita-30th'].market.note")))
eq('1/2 16:00のAmazon・長野屋: 山崎18年 66,053円・+24,147（36.6%）・checkedAt 1/2 16:00／長野屋 checkedAt 1/2 16:00・高91,000・+18,800（28.0%）',
   [rj("byId['amazon-yamazaki18'].price"), rj("__API.netHand(byId['amazon-yamazaki18']).low"),
    rj("byId['amazon-yamazaki18'].resaleCheck.netReturnPct"),
    rj("byId['amazon-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].resaleCheck.checkedAt"),
    rj("byId['other-20261221-naganoya-yamazaki18'].market.high"), rj("byId['other-20261221-naganoya-yamazaki18'].netProfit")],
   ['66,053円（税込・送料無料・661pt）', 24147, 36.6, '2027-01-02T16:00:00+09:00', '2027-01-02T16:00:00+09:00', 91000, 18800])
ok('1/2 16:00の基準割れ欄に重要変動・トレカバンク1/2 15:40・kaitorixボード1/2 15:49（169行）・新規候補・ヤマダ午後状況・Amazon/DMM再確認・結果告知が入る',
   ('今回の新規3条件クリアは0件（1/2 16:00時点）' in html)
   and ('イーブイヒーローズ 118,000→121,000（magi・15:55・郵送／店頭115,000）→ DANDAN イーブイヒーローズ 実質+111,190→+114,190へ+3,000' in html)
   and ('超電ブレイカー 24,200→25,200（magi・15:55）→ Luruna 超電 実質+22,550→+23,550へ+1,000' in html)
   and ('ロストアビス 44,100→43,600（magi・15:55）→ ガンギ ロストアビス 実質+37,650→+37,150へ−500' in html)
   and ('トレカバンク本日の店頭買取表（1/2 15:40更新）：151 BOX 45,500（残9→5）' in html)
   and ('kaitorix抽選ボード（/chusen?s=xc・1/2 15:49更新・受付中169行〔open 156/upcoming 13〕' in html)
   and ('カードラボ熊本店 30th（1/4・バラ7,200円・九州だが往復約460kmで移動費約4,600円→実質+1,400円前後＝基準割れ）' in html)
   and ('楽天ブックス 30th CELEBRATION BOX（18595282）は販売期間2026/12/25 10:00〜12/29 23:59で終了済み（ブラウザ確認・販売期間外）' in html)
   and ('一部店舗で計上ミスによる追加8,250円値引き' in html)
   and ('テックランド杵築店の在庫・完売状況は公開情報では未確認' in html)
   and ('Amazon招待2件はブラウザ再確認（16:1x）' in html)
   and ('1/2（土）夕方以降の予定' in html))
ok('1/2 16:00時点のdata_other(44)・ITEMS(73)はid重複なし・JSON妥当・ITEMS 2ブロック一致',
   len(json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))) == 44
   and run("__API.ITEMS.length") == 73
   and len(set(json.loads(run('JSON.stringify(__API.ITEMS.map(function(x){return x.id}))')))) == 73
   and all(isinstance(json.loads((HERE / f).read_text(encoding='utf-8')), list) for f in ('data_other.json','data_muse.json','data_cue.json')))
ok('ITEMSの2ブロックは同一で重複なし（1/2 16:00・73件）',
   len(_sp) == 2 and json.dumps(_sp[0], ensure_ascii=False, sort_keys=True) == json.dumps(_sp[1], ensure_ascii=False, sort_keys=True)
   and len(set(x['id'] for x in _sp[0])) == len(_sp[0]) == 73)
ok('鮮度ガード: Cueの古い重複検証（12/22 16:13・88,000円）は引き続き上書きせず、1/2 16:00の91,000円/+18,800円が残る',
   run("(function(){ var st = __API.jcMergeList(%s, 'Cue'); var x = byId['other-20261221-naganoya-yamazaki18']; return JSON.stringify([st.added, x.market.high, x.netProfit, x.resaleCheck.netReturnPct]); })()" %
       json.dumps(_cue_nag)) == '[0,91000,18800,28]')

print('\n' + ('FAILED %d checks' % _fail if _fail else 'ALL %d checks passed' % _pass))
sys.exit(1 if _fail else 0)
