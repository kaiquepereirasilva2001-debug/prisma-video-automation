# Produção de vídeos Prisma

Este repositório público usa apenas o runner Linux padrão do GitHub Actions. Não use credenciais, informações privadas ou documentos de autorização confidenciais nos arquivos ou logs. O site publicado permanece somente leitura.

## Teste integrado

O workflow Prisma - catalogo e videos consulta a Loja Prisma, registra a quantidade de produtos e valida a renderização MP4 de 12 s (1080 × 1920, H.264). O teste padrão gera imagens sintéticas, não um anúncio.

## Produção comercial (manual)

1. Confirme os direitos de uso e redistribuição da fotografia para vídeo publicitário, inclusive em artefato público do GitHub e no Pinterest. Uma foto disponível na loja não comprova permissão de reutilização.
2. Cadastre em autorizacoes.json os IDs do catálogo e URLs HTTPS das imagens autorizadas, até três por produto. Exemplo de formato fictício:
   ```json
   {"ID_DO_PRODUTO":[{"origem":"https://example.com/foto.jpg","autorizacao":"Referência pública da licença ou autorização efetivamente confirmada"}]}
   ```
   Não utilize o exemplo como autorização.
3. Na aba Actions, selecione Prisma - catalogo e videos, Run workflow e marque render_approved. São processados no máximo dois produtos por execução.
4. Revise os MP4, capas e relatório no artefato. A retenção é de um dia. Não há envio automático à Hostinger ou ao Pinterest.

Não inventar ângulos, especificações, descontos ou direitos. O fluxo usa descrições do catálogo e não realiza chamadas de IA pagas. A geração recorrente e o registro persistente de publicações ainda não estão ativados.
