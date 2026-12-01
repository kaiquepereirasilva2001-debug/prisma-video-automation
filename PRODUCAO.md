# Produção de vídeos Prisma

GitHub Actions é usado exclusivamente para desenvolvimento e testes do software, não para renderização comercial contínua ou distribuição de mídia. Consulte https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features. Nenhuma credencial ou material privado deve ser colocado no repositório público.

## Testes
O workflow consulta o catálogo, testa o exportador com dados simulados e gera um MP4 sintético. O artefato temporário não é uma URL de mídia para Pinterest.

## Fluxo comercial (fora dos runners GitHub)
1. Confirme direitos das fotografias para uso comercial. Registre IDs e fotos autorizadas em autorizacoes.json; não inclua documentos confidenciais.
2. Em um ambiente de produção permitido, execute prisma_cloud.py --render-approved. Revise o resultado e calcule o SHA256 de cada MP4.
3. Publique o MP4 aprovado no bucket prisma-videos do Supabase, em publicados/, com `python enviar_supabase.py arquivo.mp4 --slug ID --revisado`. Execute fora dos runners GitHub, em ambiente autorizado, com a credencial de Storage fornecida pelo ambiente `PRISMA_SUPABASE_STORAGE_KEY`. Não grave chaves no repositório. A automação de credenciais e a execução comercial ainda não estão configuradas.
4. Registre em videos_publicados.json o ID do catálogo, media_url (URL HTTPS direta de publicados/ no bucket prisma-videos ou da pasta de mídia da Hostinger), sha256 (64 caracteres hexadecimais) e revisado (true). Nenhum link de exemplo deve ser confundido com arquivo existente.
5. Execute publicar_links.py fora do GitHub Actions com as dependências do gerador instaladas. O exportador baixa e verifica o MP4 público, compara o SHA256 e gera resultado/pinterest.csv e links_status.json. Registros inválidos não entram no CSV.
6. Importe o CSV pelo Pinterest Business somente após conferir a pasta e os dados. A importação não é automática.

O exportador usa título, mídia, pasta Loja Prisma, miniatura em 00:01, descrição com aviso de afiliado, link individual do produto, data vazia e categoria. Os arquivos de manifestos estão inicialmente vazios. Não há armazenamento ou publicação automática, nem ambiente comercial provisionado.
