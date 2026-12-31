# Painel de Inbound SISPRO — versão pública

Página estática com os números de **Google Ads, Meta Ads e RD Station**, publicada no GitHub Pages
e **criptografada com AES-256 (StatiCrypt)**. Quem tem o link abre direto no navegador, sem login;
sem o link (ou a senha), o arquivo publicado é ilegível — inclusive para quem olha este repositório.

## Como funciona

1. `.github/workflows/painel.yml` roda de segunda a sexta, a cada 30 min, das 8h às 17h30 (Brasília).
2. Os coletores em `scripts/` leem as três APIs (somente leitura) com as credenciais guardadas em
   **Settings → Secrets and variables → Actions**. Se uma fonte falhar, o painel sai com as outras e um aviso.
3. `scripts/gerar_painel.py` monta o HTML; o StatiCrypt criptografa; o resultado vai para o Pages.
   Os dados brutos nunca são gravados no repositório nem aparecem nos logs.

## Segredos (Settings → Secrets and variables → Actions → New repository secret)

| Segredo | O que é |
|---|---|
| `PAINEL_SENHA` | Senha do painel. Trocar a senha (e o salt) invalida todos os links antigos. |
| `PAINEL_SALT` | 32 caracteres hexadecimais. Fixo, para o link continuar válido entre atualizações. |
| `GOOGLE_ADS_SA_JSON` | Conteúdo do arquivo JSON da chave da **conta de serviço** do Google Cloud (projeto com a Google Ads API ativada e nível de acesso Explorer ou superior). A conta de serviço precisa ser adicionada como usuário **somente leitura** na conta SISPRO do Google Ads. Desde 09/09/2026 a API não usa mais developer token nem exige conta administradora. |
| `GOOGLE_ADS_LOGIN_CUSTOMER_ID` | (opcional) só se o acesso for feito através de uma conta administradora. |
| `META_ACCESS_TOKEN` | Token de **usuário do sistema** (Business Manager), permissão `ads_read`, ativo SISPRO Ads. Não expira. |
| `RD_CLIENT_ID` / `RD_CLIENT_SECRET` / `RD_REFRESH_TOKEN` | App privado na RD Station App Store com acesso à conta. |

Variáveis opcionais (aba *Variables*): `GOOGLE_ADS_CUSTOMER_ID` (padrão 9362103186) e `META_AD_ACCOUNT_ID` (padrão 1766040697002047).

### Por que conta de serviço no Google
A chave de conta de serviço não expira (diferente do login OAuth em modo "Testing", que caía a cada 7 dias).
Para revogar o acesso, basta excluir a chave no Google Cloud ou remover o usuário na conta do Google Ads.

## Operação

- **Atualizar agora:** aba *Actions* → *Atualizar painel* → *Run workflow*.
- **Trocar a senha / revogar links:** altere `PAINEL_SENHA` e `PAINEL_SALT` e rode o workflow. Gere o novo link com
  `npx staticrypt --share https://avalfonso.github.io/painel-inbound-sispro/ -p SENHA --salt SALT -c false`.
- **Primeira publicação:** enquanto nenhuma API responder, o workflow usa `inicial/dados.enc` (um retrato dos
  dados de 08/12/2026, criptografado com a senha do painel). Depois que as credenciais entram, essa pasta pode ser apagada.

## Indicadores do Marketing (SISPRO e CTD)

Segunda página, em `/indicadores/`, com senha própria. O link é compartilhado **sem** a chave: quem abre digita a senha.
`scripts/indicadores.py` lê as três fontes das duas empresas e monta `indicadores/pagina.html`; o StatiCrypt tranca.
A página traz dados pessoais de leads. As fichas ficam guardadas entre as rodadas só em arquivo criptografado com a mesma senha.

| Segredo | O que é |
|---|---|
| `INDICADORES_SENHA` | Senha da página. Trocar corta o acesso de quem tinha a anterior. |
| `METAS_OPORTUNIDADES` | Meta mensal de oportunidades, no formato `SISPRO=00;CTD=00`. |

Para a CTD entrar: a conta de serviço do Google como leitora na conta CTD do Google Ads, a conta de anúncios da CTD atribuída
ao usuário do sistema do Meta (leitura) e o app do RD autorizado na conta CTD (workflow *RD Station - conectar*, conta CTD).

### Funil do RD em /indicadores/
O plano do RD não libera o funil pela API. Meses até dez/2026 vêm do segredo `FUNIL_HISTORICO` (copiado da tela do RD). Depois disso: visitantes do Google Analytics (`activeUsers`, conta de serviço como Leitor nas duas propriedades) e leads, qualificados e oportunidades contados pelo robô, com a memória em `guarda/funil.enc` (cópia trancada em `/indicadores/funil.enc`).
