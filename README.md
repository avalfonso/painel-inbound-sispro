# Indicadores do Marketing (SISPRO e CTD)

Página publicada em `/indicadores/` pelo GitHub Pages, trancada com senha (StatiCrypt, AES-256). O painel antigo, que ficava
na raiz do site, foi retirado em 31/12/2026; o código dele está no histórico do repositório.

O robô `.github/workflows/painel.yml` roda de segunda a sexta, a cada 30 min, das 8h às 17h30 (Brasília). Para atualizar na
hora: aba *Actions*, *Atualizar painel*, *Run workflow*.

O link é compartilhado **sem** a chave: quem abre digita a senha.
`scripts/indicadores.py` lê as três fontes das duas empresas e monta `indicadores/pagina.html`; o StatiCrypt tranca.
A página traz dados pessoais de leads. As fichas ficam guardadas entre as rodadas só em arquivo criptografado com a mesma senha.

| Segredo | O que é |
|---|---|
| `INDICADORES_SENHA` | Senha da página. Trocar corta o acesso de quem tinha a anterior. |
| `METAS_OPORTUNIDADES` | Meta mensal de oportunidades, no formato `SISPRO=00;CTD=00`. |
| `GOOGLE_ADS_SA_JSON` | Conteúdo do arquivo JSON da chave da **conta de serviço** do Google Cloud (projeto com a Google Ads API ativada e nível de acesso Explorer ou superior). A conta de serviço precisa ser adicionada como usuário **somente leitura** na conta SISPRO do Google Ads. Desde 09/09/2026 a API não usa mais developer token nem exige conta administradora. |
| `GOOGLE_ADS_LOGIN_CUSTOMER_ID` | (opcional) só se o acesso for feito através de uma conta administradora. |
| `META_ACCESS_TOKEN` | Token de **usuário do sistema** (Business Manager), permissão `ads_read`, ativo SISPRO Ads. Não expira. |
| `RD_CLIENT_ID` / `RD_CLIENT_SECRET` / `RD_REFRESH_TOKEN` | App privado na RD Station App Store com acesso à conta. |

Para a CTD entrar: a conta de serviço do Google como leitora na conta CTD do Google Ads, a conta de anúncios da CTD atribuída
ao usuário do sistema do Meta (leitura) e o app do RD autorizado na conta CTD (workflow *RD Station - conectar*, conta CTD).

### Funil do RD em /indicadores/
O plano do RD não libera o funil pela API. Meses até dez/2026 vêm do segredo `FUNIL_HISTORICO` (copiado da tela do RD). Depois disso: visitantes do Google Analytics (`activeUsers`, conta de serviço como Leitor nas duas propriedades) e leads, qualificados e oportunidades contados pelo robô, com a memória em `guarda/funil.enc` (cópia trancada em `/indicadores/funil.enc`).
