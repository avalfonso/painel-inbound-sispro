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
| `GOOGLE_ADS_DEVELOPER_TOKEN` | Developer token da conta gerenciadora (Google Ads → Ferramentas → Central de API). |
| `GOOGLE_ADS_CLIENT_ID` / `GOOGLE_ADS_CLIENT_SECRET` | Cliente OAuth (tipo "App para computador") no Google Cloud. |
| `GOOGLE_ADS_REFRESH_TOKEN` | Refresh token gerado com esse cliente, escopo `https://www.googleapis.com/auth/adwords`. |
| `GOOGLE_ADS_LOGIN_CUSTOMER_ID` | (opcional) ID da conta gerenciadora (MCC), só números. |
| `META_ACCESS_TOKEN` | Token de **usuário do sistema** (Business Manager), permissão `ads_read`, ativo SISPRO Ads. Não expira. |
| `RD_CLIENT_ID` / `RD_CLIENT_SECRET` / `RD_REFRESH_TOKEN` | App privado na RD Station App Store com acesso à conta. |

Variáveis opcionais (aba *Variables*): `GOOGLE_ADS_CUSTOMER_ID` (padrão 9362103186) e `META_AD_ACCOUNT_ID` (padrão 1766040697002047).

### Atenção ao Google: login que expira em 7 dias
Se o projeto do Google Cloud estiver com a tela de consentimento OAuth em **"Testing"**, o refresh token
expira em 7 dias. Em **Google Cloud → APIs e serviços → Tela de consentimento OAuth**, mude para
**"Em produção"** (ou tipo **Interno**, se for conta Google Workspace) antes de gerar o refresh token.

## Operação

- **Atualizar agora:** aba *Actions* → *Atualizar painel* → *Run workflow*.
- **Trocar a senha / revogar links:** altere `PAINEL_SENHA` e `PAINEL_SALT` e rode o workflow. Gere o novo link com
  `npx staticrypt --share https://avalfonso.github.io/painel-inbound-sispro/ -p SENHA --salt SALT -c false`.
- **Primeira publicação:** enquanto nenhuma API responder, o workflow usa `inicial/dados.enc` (um retrato dos
  dados de 08/12/2026, criptografado com a senha do painel). Depois que as credenciais entram, essa pasta pode ser apagada.
