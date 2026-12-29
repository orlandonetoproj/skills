# Entrevista de configuração

Objetivo: em uns dez minutos, saber o bastante para escrever como a pessoa. Resposta vaga aqui vira post genérico depois, então insista com carinho.

## Como conduzir

- **Uma pergunta por vez.** Espere a resposta antes da próxima.
- **Traga a sua resposta sugerida em cada pergunta.** Corrigir é mais fácil do que criar do zero.
- **O que dá para descobrir, descubra.** Peça primeiro o site e o @ e abra os dois se tiver como. Cor, produto, tom e público costumam estar lá. Pergunte só para confirmar.
- **Resposta vaga pede uma segunda pergunta.** "Qualidade" não serve: "me conta a última vez que um cliente percebeu isso". "Todo mundo" não é público: "quem foi o último que comprou?".
- **Escute o jeito de falar.** Guarde as expressões dela, do jeito que ela disse. São o tom da marca.
- Se ela tiver pressa, faça só as marcadas com ★ e anote o que faltou para perguntar outro dia.

## Perguntas

**Quem é**
1. ★ Qual o nome da marca, o @ e o site? (abra e leia antes de seguir)
2. ★ O que você vende, em uma frase que a sua mãe entenderia? Quanto custa, mais ou menos?
3. O que você faz diferente de quem cobra mais barato?

**Para quem**
4. ★ Me descreve o último cliente que fechou. O que ele disse que estava acontecendo com ele?
5. ★ Quais as três perguntas que você mais responde no WhatsApp? Escreve igual eles escrevem.
6. Por que alguém quase compra e desiste?

**Prova**
7. ★ Que números reais eu posso usar? (anos, clientes, prazo, preço, quantidade)
8. Tem depoimento ou foto de trabalho com autorização para postar?

**Voz**
9. ★ Me manda um áudio, um texto ou um post seu que você acha que ficou com a sua cara. Sem nenhum? Me explica o seu trabalho como se eu fosse um amigo num churrasco.
10. Que palavra ou estilo de post te dá vergonha alheia?

**Visual**
11. ★ Cores e logo: (proponha a partir do site) é isso? Sem marca pronta, ofereça duas combinações e uma recomendação.
12. Você tem fotos suas, do produto ou do lugar? Numa pasta eu pego direto. Se não tiver, faço só com letra e cor, e fica bom.

**Regras do jogo**
13. ★ Qual a chamada no fim de cada post? (WhatsApp, link na bio, comentar uma palavra, salvar)
14. Seu ramo tem regra de propaganda? Advocacia, medicina, odontologia, psicologia, investimento, remédio, suplemento e aposta têm. Se sim, pesquise a regra atual do conselho ou do órgão, escreva os limites no `marca.md` com a data e o link, e siga em todo post.
15. Em quais redes e quantas vezes por semana, sem se matar?

## Feche antes de gravar

Devolva em poucas linhas o que você entendeu: quem é, para quem, tom com três frases de exemplo no jeito dela, limites, visual. Só grave depois do "é isso".

Então crie `marca.md`, `gosto.md` vazio com os títulos e `marca.json`:

```json
{
  "nome": "Forno da Nena",
  "arroba": "@fornodanena",
  "logo": "logo.png",
  "cores": { "claro": "#FFF7EE", "escuro": "#2A1410", "destaque": "#E4572E" },
  "letra": "limpa",
  "realce": "cor",
  "alinhamento": "esquerda"
}
```

- `claro` e `escuro` são fundo e texto. Puxe os dois um pouco para o tom da marca em vez de branco e preto puros.
- `destaque` é a cor que se reconhece de longe. Uma só.
- `letra`: `limpa` (serve para quase tudo), `marcante` (vendas, tecnologia), `cartaz` (esporte, comida, promoção), `classica` (saúde, direito, luxo), `amigavel` (infantil, pet, bem-estar).
- `realce` do trecho em destaque: `cor`, `marcador`, `caixa` ou `sublinhado`.
- `alinhamento`: `esquerda` ou `centro`.
- `logo` é opcional. Sem ele, entra o nome escrito.

Faça na hora um carrossel de teste com a dor da pergunta 4, em duas versões de letra ou fundo, e pergunte qual é mais a cara dela. É aqui que ela vê valor, e a escolha vira a primeira linha do `gosto.md`.
