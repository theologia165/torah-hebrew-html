# 朝一トーラーの同期

制作完了後に Work が ver3/state/production.json を更新すると、専用の同期ジョブが起動します。GitHub Actions の標準 GITHUB_TOKEN によるプッシュでは後続ジョブが起動しないため、完了確定は従来どおり Work から行います。

Midrash Lab は完了済みの回の本文と音声を取り込みます。表紙は Notion から読み出し、非公開ストレージの torah/covers/NNN/cover.jpg に保存します。既存の JPEG はそのまま保存し、ほかの形式は JPEG に変換します。取得用の一時 URL は保存しません。

失敗時は Actions で再実行します。過去の表紙を更新する場合は request.json の sequences を対象の回番号の配列に変更してコミットしてください。最新回も照合します。表紙なしは NO COVER、保存と読戻しが一致した回は verified と表示されます。Notion の本文の手直しは自動反映されません。
