# Work stage｜Gmail delivery and state

## 2026-12-29決裁　Midrash Lab向け公開（旧Notion前提より優先）
2026-12-31 22時（JST）の制作から新規出力先はMidrash Labのみ。年内もNotion失敗時は同じRUNのままMidrash Lab向けに再検証し、Notionの再作成や更新を必須としない。過去ページは保存する。本文・語ID・三層研究・音声・画像の品質条件と本人への既存通知、学習履歴・会員権限は維持する。
新規の通常requestは切替後に output="midrashlab" とする。年内でもNotion障害なら同経路を選択できる。既存requestやJSON1は書き換えず、runnerの日時判定と移行用フォールバックを使う。Midrash Lab本番の同番号とrun_idを確認し、既公開なら重複登録・再送をしない。
delivery.destination=midrashlab の場合、page_id は torah-NNN、page_url は https://midrashlab.com/torah/NNN 。deliveryのPASSは取り込み用データの検証完了。本人宛ては制作完了・サイト反映確認中と書き、Notionのリンクや未確認の公開完了を記さない。件名にはjson3.title、リンクにはMidrash Labの上記URLを使う。completionとlast_completedはdeliveryの識別子をそのまま使用。配信証明・音声残件・同時更新の条件は従来どおり。切替後、production.jsonの旧Notion出力設定は過去情報として扱う。
production.jsonの更新によりsync-torah.ymlが起動する。必ずそのpushの同期結果（本文・音声の取り込みと表紙の再読）および本番のtorah_documentsとcontentsのrun_id・公開・節数・音声数を突合する。制作のPASSと実際の公開を区別する。不一致は既存のver3/midrash/request.jsonで対象sequencesのみ同期を再開し、作り直さず、未解決時は担当と先生に報告。翌朝メールは別判定。


RUNの最後に、途中失敗があっても接続済みGmail自身（to: me）へ実送信する。送信前に同日・同NNN・同件名のSentを検索し、重複を防ぐ。

- `delivery.json.status == PASS`：`ver3/templates/gmail-success.txt`を使い、件名をNotionページ名に一致させる。page_url、CALLOUT2、完了、FANBOX、Facebookを記し、合格画像を添付する。
- `PARTIAL / BLOCKED / FAIL`：`ver3/templates/gmail-partial.txt`を使い、「【未完了】＋Notionページ名」で送る。成功成果物、失敗工程、status・message、対象、直前成功工程、再試行、代替経路、確定／推定原因、残作業、媒体別実装数を具体的に記す。合格画像だけ添付し、別回画像を代用しない。

一時的送信失敗はSentに存在しないことを確認して最大2回再試行する。認証・権限・ツール不存在では同じ操作を連打しない。

`audio-quality.json`がある場合は音声品質管理部の結果を確認し、機械検査と内容検品を区別して記す。`CONTENT_REVIEW_PENDING`を「全節の音声内容検品PASS」と報告しない。配信整合のPASSと音声品質のPASSは別の証明である。

`audio-boundary/finalization.json`がある場合は、境界検品・修復有無・採用音声・未解決の節と理由をメールへ記す。API利用不能・予算到達・修復失敗も省かない。媒体が揃った配信は境界未解決でも通常の完了メールに残件を併記する。配信完了と修復完了を混同せず、全節内容検品PASSと書かない。

送信後はSentを再確認する。配信条件PASSかつ送信確認済みの場合だけ、次の二つを同一コミットで記録する。

1. `ver3/runs/{run_id}/completion.json`を作成する。`schema_version`は`1.0-work-completion`、`run_id`、3桁`sequence`、`delivery_status: PASS`、deliveryと同じ`page_id`／`page_url`、`gmail.message_id`／`gmail.subject`／`gmail.sent_verified: true`、UTCの`completed_at`を必須とする。
2. `ver3/state/production.json`の`last_completed`へ同じrun_id・page・Gmail証明を記録し、`next_sequence`と`next_passage`を次の標準アリヤーへ一つだけ進める。

`delivery.json=PASS`だけでは完了ではない。Actionsの最終完了ゲートは、delivery、completion.json、production stateの三者とGmail証明が一致した場合だけ`next_action=NONE`を返す。不一致時は同じNotionページを再作成せず、`SEND_SUCCESS_EMAIL_AND_ADVANCE_STATE`へ戻す。

新しい境界検品RUNでは、completion.jsonの`audio_boundary.finalization_sha256`へfinalization.jsonのファイルSHA256を転記する。報告が必要な場合はメール実送信とSent確認後に`audio_boundary.disclosed_in_email: true`を記す。境界未解決自体は番号進行を止めない。
