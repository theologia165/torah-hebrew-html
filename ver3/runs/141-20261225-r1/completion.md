# 141 未完了報告 — 2026-12-25

status: BLOCKED
run_id: 141-20261225-r1
production state: next_sequence=141 / last_completed=140（未変更）

## 成功済み

JSON1/JSON1.1 45節550語。JSON2全件意味監査WORK_JSON2_QUALITY=PASS、本番validator STRUCTURE_PASS。節解説45＋受けとめ45、チャンク6、アリヤー研究4。HTML45件および節別r1/r2音声45組は生成済みで保持。

## 失敗と根拠

Actions https://github.com/theologia165/torah-hebrew-html/actions/runs/51789851514 。GITHUB_ACTIONS_PIPELINEの音声機械検査、RuntimeError: Audio machine inspection failed; see audio-quality.json、exit1。直前成功工程JSON2_COMPOSED。handoff=SEND_PARTIAL_EMAIL_KEEP_STATE。delivery.jsonは未生成でHTTP404。Notionページ未作成。

確定：出31:9 audio/141_31_9_r2.mp3、10語。r1=6.138776秒、atempo=0.486841769456、理論r2=12.60938642725645秒、実測r2=12.486531秒、差0.12285542725645016秒が許容0.09秒を超えた。r2_wps=0.800862945841403。第一音源KiTisa-1は550ラベル/550語、音源外0。音源欠損と分類していない。atempo/符号化に由来する時間差が推定原因だが未再現で内訳未確定。音声の語欠落を時間差だけで確定しない。

別の確定事項：runner.pyはmachine_status!=PASSで例外終了し、1節の機械不合格が正常媒体のPARTIAL配信へ分岐しない。媒体別継続方針と実装に差分がある。成功したJSON2・HTML・他節音声は破棄していない。

再試行：生成/機械検査1回。原因未変更で同じ操作を反復しない。TTS等代替未実施（物理欠損ではない）。閾値緩和・無音追加による帳尻合わせ・語尾切断なし。

## 配信と残作業

Notion本文/HTML/音声は各0/45。Pages公開検証、画像handoff、境界観察には未到達。表紙未生成。全節内容検品はPENDING、境界修復・採用も未実施。API利用不能/予算到達ではなく、その前の機械検査停止。合格画像がないため添付なし、過去RUN代用品なし。

残作業は31:9変換時間差の再現と安全な処理修正・回帰検査、および不良媒体を分離して正常媒体を継続するPARTIAL分岐の整備。その後、同じRUNの音声境界観察、画像QA/R2、Pages/Notion、最終Gmailを実施。次番号142や新規141RUNへ進めない。

## Gmail証明

接続済み本人へto:meで未完了メール実送信済み。件名【未完了】141｜出エジプト記30:11–31:17。message_id=1a2ad54b6f488d28。2026-12-25T13:12:20Z。full readのSENT・自己宛先・件名・本文一致と当日Sent検索1件を確認。PASS completion.jsonは作成しない。production stateは変更しない。
