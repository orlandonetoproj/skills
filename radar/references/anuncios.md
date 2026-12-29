# Ler a Biblioteca de Anúncios

Monte os links e mande para a pessoa abrir, com o país e a frase já trocados:

```
https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=BR&media_type=all&q=%22frase%20do%20cliente%22&search_type=keyword_exact_phrase
```

- `search_type=keyword_exact_phrase` com aspas evita uma enxurrada de anúncio nada a ver. Se vier menos de dez, tente `keyword_unordered`.
- Para ver uma marca só: ela pesquisa o nome, clica na página da marca e copia de lá.
- Mande de 3 a 5 links: o nome do produto, a dor na voz do cliente, o resultado que ele quer, e o nome de dois concorrentes.
- Alguns tipos de anúncio (crédito, emprego, moradia, política) têm filtro próprio.

**O que pedir, com estas palavras ou parecidas**

> Abre este link no computador. Desce a página umas cinco vezes, até carregar bastante anúncio. Aí aperta Ctrl+A e Ctrl+C (no Mac, Cmd+A e Cmd+C), volta aqui e cola. Pode vir tudo bagunçado, eu arrumo.

No celular não dá para copiar a página: peça de cinco a dez prints, com o nome de quem anuncia e a data aparecendo.

**Como ler.** Grave cada cola em `radar/<data>/copiado-1.txt`, `copiado-2.txt` e rode:

```bash
python3 scripts/ler-anuncios.py radar/<data>/copiado-*.txt --json radar/<data>/anuncios.json
```

Sai uma tabela por anunciante (quantos, o mais velho, quantos com mais de 30 dias, quantos novos) e os anúncios há mais tempo no ar, com link. O leitor depende das palavras da página. Se der zero ou nome trocado, a Meta mudou algo: leia o texto você mesmo. Sem terminal, leia direto da conversa e conte à mão.

Antes de seguir, diga quantos anúncios e quantos anunciantes chegaram. Menos de dez, peça outra busca.

**O que cada sinal quer dizer**

| na tela | leitura |
|---|---|
| no ar há mais de 30 dias, e a marca subiu anúncio novo na última semana | está vendendo e ampliando. Estude este |
| no ar há mais de 60 dias, sozinho | dá resultado ou foi esquecido. Veja se a página de destino está atual |
| muitos anúncios, todos com menos de 7 dias | teste. Ainda não provou nada |
| "3 anúncios usam esse criativo e texto" | o criativo ganhou e foi replicado para outros públicos |
| "contagem de impressões baixa" | quase não gastou. Não aprenda com ele |
| sumiu entre uma rodada e outra | provavelmente cortado. O gancho pode ter cansado |

A Biblioteca **não** mostra venda, custo nem lucro, e para anúncio comum no Brasil não mostra verba. Tempo no ar é pista, não prova. Escreva assim no relatório.

**Destrinche os 8 a 12 melhores**
- **gancho:** a primeira frase ou os três primeiros segundos
- **ângulo:** medo de perder, tempo, dinheiro, status, alívio, curiosidade
- **prova:** número, tela do produto, cliente falando, especialista, nenhuma
- **oferta:** teste grátis, preço, desconto, diagnóstico, conversa
- **formato:** pessoa falando, tela, depoimento, imagem com texto, carrossel
- **destino:** WhatsApp, página, formulário, perfil

Junte por ângulo e conte **anunciantes**, não anúncios. Uma marca com 40 anúncios iguais é um voto só.

Abra a página de destino dos três primeiros. O anúncio promete, a página confessa: é lá que aparecem preço, garantia e para quem é.

**Outras vitrines,** se o público estiver lá: Central de Transparência de Anúncios do Google e a biblioteca de anúncios do TikTok (a cobertura do Brasil varia; se vier vazia, diga).
