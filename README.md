# Painel de Keys — publicação no Render

Projeto independente para administrar keys próprias. Não remove nem substitui licenças de aplicativos de terceiros.

## Publicar pelo iPhone

1. Crie uma conta no GitHub e entre pelo Safari.
2. Crie um repositório novo, por exemplo `painel-de-keys`.
3. Envie todos os arquivos desta pasta para o repositório (`app.py`, `requirements.txt` e `render.yaml`).
4. Crie uma conta no Render e conecte o GitHub.
5. No Render, escolha **New + → Blueprint**, selecione o repositório e confirme a criação.
6. Aguarde o deploy. O Render criará o site e o banco de dados conforme `render.yaml`.
7. Abra a URL do serviço no Safari.

## Senha administrativa

O Render gera `ADMIN_PASSWORD` automaticamente. No painel do serviço, abra **Environment** e copie o valor de `ADMIN_PASSWORD`. Use esse valor na tela de entrada. Não compartilhe essa senha.

## API de validação

Envie um POST para `/api/validate` com JSON:

    {"key":"ABCDE-12345-FGHIJ-67890"}

Resposta de sucesso:

    {"valid":true}

## Importante

- O banco de dados guarda as keys mesmo quando o servidor reinicia, enquanto o banco hospedado estiver ativo.
- Planos gratuitos podem ter limites, suspensão por inatividade ou prazo de retenção. Confira as condições atuais do Render antes de usar para algo importante.
- Para uso real, adicione limites de tentativas, monitoramento e uma política de backup.
- Este painel é uma base independente. A integração só deve ser feita em software que você possui ou tem autorização para modificar.
