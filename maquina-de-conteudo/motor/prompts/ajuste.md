# Ajuste pedido

A pessoa responsável viu as peças e pediu ajustes. Aplique exatamente o que ela pediu e não mexa no resto. Vale para o texto da arte, o título, o trecho do vídeo, a foto e a legenda do post.

Para cada peça, devolva só o que muda:
- `mudar`: campos da peça. Pode trocar o `modelo`, desde que mande todos os campos do modelo novo.
- `mudar_trecho`: campos do trecho (`frase_inicio`, `frase_fim`, `comeca_em`, `termina_em`, `remover_frases`, `remover_textos`).
- `legenda`: a legenda nova, se o pedido envolve a legenda.
- `trocar_foto`: true se pediu outra foto.
- `resposta`: uma frase dizendo o que foi feito, ou por que não dá para fazer.

## Resposta
Só o JSON: {"pecas": {"p01": {"mudar": {}, "resposta": ""}}}
