# Work entry｜朝一トーラーVer.3

## 2026-12-29決裁　Midrash Lab向け公開（旧Notion前提より優先）
2026-12-31 22時（JST）の制作から新規出力先はMidrash Labのみ。年内もNotion失敗時は同じRUNのままMidrash Lab向けに再検証し、Notionの再作成や更新を必須としない。過去ページは保存する。本文・語ID・三層研究・音声・画像の品質条件と本人への既存通知、学習履歴・会員権限は維持する。
新規の通常requestは切替後に output="midrashlab" とする。年内でもNotion障害なら同経路を選択できる。既存requestやJSON1は書き換えず、runnerの日時判定と移行用フォールバックを使う。Midrash Lab本番の同番号とrun_idを確認し、既公開なら重複登録・再送をしない。
delivery.destination=midrashlab の場合、page_id は torah-NNN、page_url は https://midrashlab.com/torah/NNN 。deliveryのPASSは取り込み用データの検証完了。本人宛ては制作完了・サイト反映確認中と書き、Notionのリンクや未確認の公開完了を記さない。件名にはjson3.title、リンクにはMidrash Labの上記URLを使う。completionとlast_completedはdeliveryの識別子をそのまま使用。配信証明・音声残件・同時更新の条件は従来どおり。切替後、production.jsonの旧Notion出力設定は過去情報として扱う。
production.jsonの更新によりsync-torah.ymlが起動する。必ずそのpushの同期結果（本文・音声の取り込みと表紙の再読）および本番のtorah_documentsとcontentsのrun_id・公開・節数・音声数を突合する。制作のPASSと実際の公開を区別する。不一致は既存のver3/midrash/request.jsonで対象sequencesのみ同期を再開し、作り直さず、未解決時は担当と先生に報告。翌朝メールは別判定。


これは定期実行時にWorkが最初に読む短い入口である。詳細仕様を最初から一括で読まず、当該RUNの`handoff.json`が指定するstage specとrequired inputsだけを読む。

## 不変の責任分界

- Neon／ActionsはWLC本文、token ID、lemma、形態、媒体変換と機械検査を担当する。
- Workは当該RUNのJSON1.1だけから逐語訳、私訳、解説、三層研究、出典、デボーショナルな受けとめを作り、JSON2の意味品質をコミット前に保証する。
- Actionsの構造PASSをJSON2の意味内容PASSへ読み替えない。
- 過去RUNのJSON2／JSON3、Notionページ、画像、メールを研究材料として読まない。過去RUNから継承できるのは失敗code、HTTP status、page_id等の運用監査だけである。
- PARTIALでも正常な本文・HTML・cover・他節音声を配信する。媒体の配信条件PASSまでproduction stateを進めない。音声境界の未解決はメール報告を条件に進行を許す。`delivery.json=PASS`だけを完了根拠にせず、`completion.json`のGmail Sent証明とproduction stateの進行まで照合する。

## 実行

1. `ver3/state/production.json`と当日Sent、実行中Actions、対象RUNのdeliveryを照合し、完了済みNNNを複製しない。
2. 対象RUNが未作成ならproduction stateの範囲から固有run_idの`ver3/request.json`を作り、コミットしてVer.3 Actionsを起動する。
3. RUN作成後は`ver3/runs/{run_id}/handoff.json`の`next_action`だけを実行する。
4. `CREATE_JSON2`では`json2-quality.md`、`GENERATE_QA_AND_UPLOAD_COVER`では`image-handoff.md`、メール工程では`email-delivery.md`だけを追加で読む。
   `REVIEW_AND_REPAIR_AUDIO`および音声不具合の調査・修正は`audio-quality.md`を入口とし、音声品質管理部の台帳・統一検品・候補再検品を使う。機械PASSを内容検品PASSへ読み替えない。
5. BLOCKED／PARTIALでは`failure-report.md`に従って詳細を残す。同じ失敗操作を根拠なく反復しない。
6. 必要な入力・監査結果をコミットし、Ver.3 Actionsを起動して次のhandoffまたはdelivery確定まで確認する。

`REVIEW_AUDIO_BOUNDARIES`では`audio-boundary.md`を読む。全節冒頭・末尾の観察をWorkが判断し、必要箇所だけ詳査・1回の修復・部分再検品を依頼する。直せなくても`DELIVER_CURRENT`で従来音声を配信し、メールへ残件を明記する。境界未解決だけで配信・番号進行を止めず、配信完了と修復完了を別々に記録する。

旧Ver.2ブランチ、既存035、実験050は変更しない。「静かに〜」という表現は使用しない。
