# 148-20270102-r1 — JSON2_QUALITY_BLOCKED

- 確認日時：2027-01-02T13:09:40Z。Work意味品質PASSなし。JSON2を作成・コミットせず、productionはnext_sequence=148を維持。未完了による自動メールは送らない。
- 範囲：ヴァヤクヘル第1、出35:1–20、20節223token。requestはoutput=midrashlab。
- 直前成功：request commit14caa7e3a45b9c896af23ae1fa08d41e118b525c、Ver.3 Actions53301482813でJSON1/JSON1.1取得。handoff next_action=CREATE_JSON2。
- 失敗工程：Workの入力・意味品質監査。操作は全tokenの主形態segmentの存在・帰属の照合。HTTP失敗ではなく取得は成功。分類：SOURCE_MORPHOLOGY_CONFLICT / MORPH_SEGMENT_MAIN_LANGUAGE_MISMATCH。
- 対象：Exod.35.6、token_id32494、surface=וְשֵׁ֥שׁ、lemma_raw=c/8336 b、morph_raw=HC/Acfsa。lexeme.pos_code=N、strong_number=8336。lexemeの語義は亜麻布。
- 実際のmorph_segmentsは、segment1 HCがis_main=true・pos_code=C・language_code=H。segment2 Acfsaがis_main=false・pos_code=c・language_code=A。接続詞が主部となり、語本体がアラム語として分解されている。全223tokenの主segmentを走査し、この型の要確認は1件。
- 固定MorphHB commit3d15126fb1ef74867fc1434be1942e837932691f、wlc/Exod.xml、Exod.35.6のid02yHDを読み取り照合。原ソースにもlemma=c/8336 b、morph=HC/Acfsaがある。生コードの不整合をWork側の転記誤りとしない。DBの取り込み・分解の実装根因は未確定。Ac（数詞）の分類と名詞lexemeの不一致も別に要照合。
- 日本語の語義「亜麻布」が推定不能なのではない。語義だけ正しく付けても、読者がホバー等で誤った主部・言語・形態を学ぶおそれがあるため、全tokenの対応をPASSにできない。
- 再試行：同じデータの無変更再取得・Actions再起動は0。固定ソース照合1回。代替JSONや過去RUNを使わず、本文・lemma・morph・token ID・既存JSON1/1.1を変更しない。
- 残作業：Neon/形態分解担当が固定ソースと分解規約を照合し、非H接頭辞segmentのAを言語識別と誤認していないか調査。少なくとも接続詞HCと形容詞/数詞Aの識別、is_main、言語の回帰例を検証する。原ソースの品詞疑義と分解器の誤認を混同しない。本文データを無断補正しない方法と同一RUN証拠の扱いを確定後、同じ148-20270102-r1のCREATE_JSON2から入力再監査し、逐語訳・私訳・三層研究・全件意味監査・本番validatorを経て再開する。
- 担当：朝一トーラー担当（照合・復帰）、Neon/形態分解担当（修復）。期限：次回通常制作前に原因・修正可否を照合。未解決なら同一RUNを維持し番号を飛ばさない。
- 画像・音声・本人完成通知・サイト公開は未着手。既刊147は同run・published=true・本文9/音声9と前回sync成功を照合済み。148の既存RUN・Sent・本番行は事前に0件。
- roles索引とy02全文をprivate GitHub mainから取得し見出しを照合。既読印と実際の内容、配信と学習内容を別確認する教訓を適用。PC/Vault接続は利用不可、学校演習の効果は本番効果と扱わない。
- 定期タスクは有効・activeを照合し、停止・削除・変更なし。当該処理だけを隔離。next_run_time表示は実行中の当夜枠であり、未来表示への更新は未観察。翌日22時の日次規則を維持し、次回の稼働を記事完了と別に確認する。

## 本人の再試行依頼後の再調査（2027-01-02T14:43:40.493Z）

- 同一RUNを照合。production next_sequence=148、147が本番公開済み（9節・9音声）、148の本番行・Sentは0、Ver.3の並行Actionsなし。request/handoffは前回のまま。既存JSON1/JSON1.1は変更していない。
- 根因確認：読み取り専用で `experiments/050-postgresql/import_morphhb.py` の `_parse_segment_fields` と `parse_morphology` を抽出。後続segmentの先頭Aもアラム語の言語識別符号と解釈していた。MorphHB公式仕様（https://hb.openscriptures.org/parsing/HebrewMorphologyCodes.html）は言語識別を形態文字列全体の先頭に付す。固定ソースの両語を照合（35:2 id02KDK、35:6 id02yHD）。実験050は読み取りのみ。
- 全223語で現行分解器を再現した結果、保存されたsegmentと223/223一致。後続segmentのAが小文字の形容詞subtypeに続く場合は言語識別として除去しない修正案で再比較し、5回帰例PASS、変更は2語のみ（他221語のsegmentは同一）。出35:2 token32219、HTd/Aomsa：第1segment T/dの主部指定を解除、第2segmentを主部としてH/A/o/m/s/a。出35:6 token32494、HC/Acfsa：第1segment Cの主部指定を解除、第2segmentを主部としてH/A/c/f/s/a。Neon DTWorksの現在の2 token行と4 segment行を読み取り照合し、旧値の再現を確認。
- 35:6の原コードAcfsa自体は基数の形容詞分類だが、同じ語のlexeme 8336bは名詞で亜麻布（BDB s.v. שֵׁשׁ、出35:6参照、https://www.blueletterbible.org/lexicon/h8336/lsb/wlc/0-3/）。修正案は機械分解の誤りだけを直し、生コードの学術的疑義は本文研究で明示する。原文、原コード、lemma、IDを変えない。
- 同じ形のDB候補は形態segmentの読み取り集計で4,706 token（全体の学術監査は未実施、全件が同一原因と確定した数ではない）。過去記事・他箇所の一括修正は実施しない。Midrash Labのホバーは /api/hebrew/passage から現行Neonの形態を取得する実装なので、JSON2に訳注を足すだけでは表示上の根因が残る。
- 修復案（未適用）：対象2 tokenに絞り、Neonの派生形態フィールド（tokens.main_pos_code/gender_code/number_code/state_code と morph_segmentsの主部・言語・品詞・subtype・性数状態）を旧値一致条件・単一トランザクションで訂正し、原値・差分を保存。固定ソース照合を行うActionsで修正後のJSON1/JSON1.1を再取得し、旧ファイルを履歴で保持した上で同じ148 RUNの入力を改訂する。本文/ID/lemma_raw/morph_raw/lexemeは不変と全件比較し、JSON1/JSON1.1のhashとhandoffを再確定。異常時は旧派生値へ戻す。既存の不変成果物の再生成はREADMEおよびprepare.saveの禁止事項に対する限定例外となるため本人決裁待ち。Workによる既存JSON1/1.1手修正はしない。承認されない場合は元RUNの保留を維持。承認後は同じCREATE_JSON2から再開。
- 再試行の結果：根因再現・修正案の比較試験は成功。本番DB更新、JSON2、画像、音声、公開、メールは未実施。無変更Actions再実行なし。定期タスク active/enabled、次回2027-01-03 22:00 JST。停止・設定変更なし。y02全文/担当見出し、最新1/2日次と運用資料を再確認。表示と実際のデータの一致を判断基準に適用。次の確認は本人決裁後、または次回通常制作前。

## 本人承認・原本保全

- 2027-01-02 JST、本人「承認します。」。上記2語の派生形態のみを訂正し、同一RUNを固定ソースから再生成する限定例外。旧JSON1/JSON1.1を同一Git blobで `pre-morph-repair/` に保全。DB更新前の原本保存。

- 保全commit 3b3d8f4dbde60e5acc1417d773f8002988d89198。本人承認対象のDB二語を旧行全フィールド・旧segment全フィールド一致条件で単一トランザクション更新。再読PASS、token2行とsegment4行以外変更なし。全223語の再生成候補は2語のみ差分、原文・ID・lemma・morph_raw・lexeme不変。旧digest `237c63b4128694f83d2886d8f3ccaa2e4d135d221f6211e668d5214ad11543d3`、期待新digest `76ce013559cbc041d5dad3f81001bbf4fc539b146514ba0ab78c728a30d4d53e`。固定ソースとNeonをActionsで再照合する148限定保全ガードを追加。実際の再取得PASSまでは意味監査を再開しない。

## 再取得・JSON2意味監査

- Actions 53313705759 success。固定ソース照合・全223語完全比較PASS。再出力commit cec549c4、JSON1 `76ce013559cbc041d5dad3f81001bbf4fc539b146514ba0ab78c728a30d4d53e`、JSON1.1 `3ed7069e46a9fa3fde126c69f04396e25dcaf848c2ec2236d9014e99107179a9`。既存の保全blobは維持。
- WORK_JSON2_QUALITY=PASS。修復後の同一RUN JSON1.1を用い、20節223 tokenのID・順序・表層・lemma・形態と日本語逐語訳を全件照合。lexeme nullの4語（32221,32228,32095,32171）は前置詞＋代名詞接尾辞で、形態から意味確定。空欄・lookup miss・仮文・同文反復なし。形態原注記と語彙分類の差（32494）は出35:6の本文研究に明記し、原ソースは不変。20節私訳・節固有の詳説とデボーショナル各20、4チャンク、アリヤー研究4論点（文学、ラビ、物質文化、教父）を個別に監査。出典は実際に取得内容・該当箇所を照合、本文独自分析は空配列。デボーショナル出典空配列。日本語段落先頭・禁止表現を確認。
- 本番の `python ver3/scripts/validate_json2.py ver3/runs/148-20270102-r1` 実JSON2でSTRUCTURE_PASS（20節）。構造検証と意味品質は別判定。過去RUNの研究・画像・メールの再利用なし。次はActionsで音声境界・表紙工程へ進む。

## 制作・本人通知・本番公開の復旧確定

- 確認日時 2027-01-02T15:25:34.918Z。制作・公開・送信・定期稼働は独立判定。入力修復・JSON2品質監査は上記証明を維持。
- 音声：Actions 53314763544、53315145306、53315480290 success。20節実装済み。39境界観察、38 PASS、35:1/head初回4秒は第三語 אֶת が聞き取れずFAIL。唯一の原音0–6秒の詳査で三語を確認、開始切り出し0秒、音欠落なし、修復0回・現行20音声維持。初回FAILは未解決のまま、全内容検品はCONTENT_REVIEW_PENDING。予約見積0.3828115208 USD、8要求、上限内。メールに明示済み。
- 表紙：当日入力三層のみ、fresh生成1回、本文忠実性・主題構図・可視人体・文字を独立監査。採用JPEG 1200×630、383690 bytes、SHA256 00624e74ff630674aaaa97dcc892f7a82cf097c5114bc217967789e86b1a0c1c。R2直接PUT 200、cover-ready.json commit 6256955ea83da4bc7af284f834fc3e061c83738e。Actions 53316468579 success、R2再取得・SHA一致、delivery PASS（IMPORT_PACKAGE）、表示20・音声20・欠落0。
- 本人通知：唯一のSent確認済み、Gmail 1a2d6fe615e3f0fe、件名「148｜出エジプト記35:1–20」、JPEG添付383690 bytes・SENT/INBOXラベル、サイト反映確認中の文言、境界未解決開示。completion.jsonとproductionを同一commit ff7a9fa6de9a0ff0a97ad468aec400c758880603、次番号149、第2アリヤー出35:21–29。最終Actions 53316953839 success、handoff COMPLETE/PASS/NONE。
- 公開：同期Actions 53316953889 success（同じpush）。ログ「148 R2 cover verified」「Verified 1 missing [] failed []」。本番DBのtorah_documents・contents結合で同一run_id 148-20270102-r1、published=true、1行、JSON1/2/3各20節、audio_filenames 20。https://midrashlab.com/torah/148 。初見利用者としての画面実操作・本文/音声への到達と復帰はブラウザー許可が得られなかったため未確認。DB公開証明と別判定。閲覧権限は変更なし。追加メールなし。
- 定期稼働：タスク6a9e47990450819199a13a91b5417790 enabled=true、active、次回2027-01-03 22:00 JST。停止・設定変更なし。朝一148の障害 TORAH-148-MORPH-3 resolved（private alerts.json 検証済み）。一般分解器の後続A識別の対応・候補全件の学術監査は別件、対象2語以外の既刊一括修正は行わない。次回149制作で全語の主部・言語照合を継続し、形態分解担当に一般化の可否・試験を引き継ぐ。画面実操作の確認は許可後の次回審査で実施。
