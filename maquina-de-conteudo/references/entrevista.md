# Entrevista da marca

Objetivo: em uns dez minutos, saber o bastante para que ninguém perceba que foi uma máquina. Resposta vaga aqui vira post genérico depois, então insista com carinho.

## Como conduzir

- **Uma pergunta por vez**, e sempre com a sua resposta sugerida. Corrigir é mais fácil do que criar do zero.
- **O que dá para descobrir, descubra.** Peça primeiro o @ e o site e abra os dois se tiver como. Cor, tom, público e produto costumam estar lá. Pergunte só para confirmar.
- **Resposta vaga pede outra pergunta.** "Todo mundo" não é público: "quem foi o último que te procurou e o que estava acontecendo com ele?".
- **Guarde o jeito de falar**, com as palavras dela. É o tom da marca.
- Com pressa, faça só as marcadas com ★.

## Perguntas

1. ★ Nome que aparece nos posts, @ e site.
2. ★ Quem fala nos vídeos e do que entende? Em uma frase que a sua mãe entenderia.
3. ★ Quem precisa ver isso? Me descreve a última pessoa que te procurou e o que ela te disse.
4. Qual pergunta essa pessoa tem na cabeça antes de te achar?
5. ★ Me manda um post, um áudio ou um texto seu que ficou com a sua cara. Que palavra ou estilo te dá vergonha alheia?
6. ★ O que você quer que a pessoa faça depois de ver? (seguir, salvar, comentar, chamar no WhatsApp, link da bio)
7. Como você fala do seu trabalho sem parecer propaganda? Me dá uma frase.
8. ★ O que nunca pode sair? (preço, promessa, nome de cliente, concorrente). Seu ramo tem regra de propaganda? Se tiver, pesquise a regra atual, escreva os limites e mostre a ela.
9. ★ Cor principal, e que letra combina mais: veja as opções abaixo.
10. ★ Uma foto de perfil. E, se tiver, de seis a trinta fotos boas, em pé, sem texto por cima. Selo de verificado: só se a conta tiver mesmo.
11. Que palavras do seu ramo o celular sempre escreve errado? (siglas, nomes, marcas)
12. De que assuntos você mais fala? Agrupe em três a seis áreas: o calendário alterna entre elas.
13. Em quais redes e quantas vezes por dia, sem se matar?

**Letras dos títulos**

| nome | jeito |
|---|---|
| `impacto` | condensada e em maiúsculas, a mais usada em corte |
| `moderna` | larga e em maiúsculas |
| `limpa` | neutra e pesada |
| `amiga` | arredondada, simpática |
| `marcante` | de personalidade, para marca criativa |
| `elegante` | com serifa, para marca mais fina |

## Feche antes de gravar

Devolva em poucas linhas o que entendeu: quem é, para quem, tom com duas frases de exemplo no jeito dela, limites, cor e letra. Só grave depois do "é isso". Então crie um arquivo com as respostas e rode `python motor/maquina.py marca respostas.json`:

```json
{
  "id": "forno-da-nena",
  "nome": "Forno da Nena",
  "arroba": "@fornodanena",
  "assinatura": "PÃO DE FERMENTAÇÃO NATURAL",
  "hashtag": "",
  "verificado": false,
  "foto": "/caminho/foto-de-perfil.jpg",
  "fotos": ["/caminho/pasta-de-fotos"],
  "idioma": "pt",
  "letra": "amiga",
  "cores": { "destaque": "#E4572E", "legenda_chave": "#FFB38A", "fundo_editorial": "#FFF7EE" },
  "areas": [["Fermento", ["fermento", "levain"]], ["Receita", ["receita", "massa"]], ["Bastidor", []]],
  "termos": ["levain", "autólise"],
  "correcoes": [{ "de": "leva em", "para": "levain" }],
  "perfil": {
    "quem_fala": "Nena, padeira há 12 anos, vende em casa e por encomenda.",
    "com_quem": ["quem tentou fazer pão em casa e saiu pedra", "vizinho que compra toda semana"],
    "pergunta": "Por que o meu pão não cresce?",
    "tom": "Conversa de cozinha. Brinca com o próprio erro. Nunca fala difícil.",
    "palavras": "Diz 'massa viva' e 'sem pressa'. Não diz 'artesanal premium'.",
    "ponte": ["É o que eu faço aqui todo sábado de madrugada."],
    "chamadas": ["Salva para o próximo pão", "Me conta nos comentários o que deu errado", "Encomenda pelo link da bio"],
    "nao_fazer": ["Prometer resultado de saúde", "Falar mal de padaria", "Citar preço"]
  }
}
```

- `legenda_chave` é a cor da palavra forte na legenda do vídeo. Sem ela, vale a de destaque.
- `areas`: nome e as pistas que identificam o assunto. A última pega o que sobrar.
- `termos` ajudam a transcrição a acertar; `correcoes` consertam o que ela insiste em errar.
- Cor clara demais para ler não é problema: o motor escurece só onde a letra precisa.

Depois rode `python motor/maquina.py amostra forno-da-nena`, abra `marcas/forno-da-nena/amostra.jpg`, veja você mesmo e mostre a ela: "é essa a cara?". Só siga para o vídeo depois do sim.
