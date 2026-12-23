# CineMatch IA

Aplicação web de recomendação personalizada de filmes, séries e animes.

## Stack
- Front-end: HTML, CSS e JavaScript
- Back-end: Python + FastAPI
- Banco: SQLite
- Catálogo inicial: JSON
- IA: Gemini API (chamada exclusivamente pelo back-end)

## Estrutura
```text
cinematch-ia/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── security.py
│   │   ├── routers/
│   │   │   ├── auth.py
│   │   │   ├── catalog.py
│   │   │   └── recommendations.py
│   │   └── services/
│   │       └── gemini_service.py
│   ├── data/catalog.json
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── login.html
│   ├── cadastro.html
│   ├── detalhes.html
│   ├── css/styles.css
│   └── js/
│       ├── api.js
│       ├── app.js
│       └── auth.js
└── .gitignore
```

## Preparar o ambiente (Windows / PowerShell)

1. Instale Python 3.11 ou superior.
2. Abra o terminal na pasta `backend`.
3. Crie e ative o ambiente virtual:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

4. Copie `.env.example` para `.env` e preencha `GEMINI_API_KEY` depois de criar sua chave no Google AI Studio.
5. Inicie a API:

```powershell
uvicorn app.main:app --reload
```

6. Acesse `http://127.0.0.1:8000/docs` para conferir a API.
7. Abra o front-end com uma extensão de servidor local (por exemplo, Live Server no VS Code), usando `frontend/index.html`.

## Configuração do frontend

O arquivo `frontend/js/api.js` mantém o endereço local `http://127.0.0.1:8000` quando o frontend é aberto em `localhost` ou `127.0.0.1`. Em produção, defina `window.CINEMATCH_API_URL` antes de carregar `js/api.js`, apontando para a URL pública do backend. Exemplo:

```html
<script>
  window.CINEMATCH_API_URL = "https://sua-api.onrender.com";
</script>
<script src="js/api.js"></script>
```

Se frontend e backend forem servidos pela mesma origem, a configuração pode permanecer vazia e as chamadas `/api/...` serão relativas.

## Banco de dados e implantação

O projeto utiliza SQLite. `DATABASE_URL` agora é efetivamente utilizado pelo backend. Caminhos relativos são resolvidos a partir da pasta `backend`, preservando o banco local existente (`backend/cinematch.db`).

Para um serviço no Render com disco persistente montado em `/var/data`, configure a variável:

```text
DATABASE_URL=sqlite:////var/data/cinematch.db
```

O disco persistente deve estar efetivamente anexado ao serviço nesse caminho. Sem disco persistente, o sistema de arquivos de uma implantação pode ser efêmero e os dados SQLite podem ser perdidos em novas implantações. Para múltiplas instâncias ou maior concorrência, planeje a migração para PostgreSQL.

Comando de inicialização típico do backend:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Configure `FRONTEND_ORIGIN` com a origem pública do frontend. Para permitir mais de uma origem, separe-as por vírgula, sem caminhos (por exemplo, `https://site.exemplo.com,http://127.0.0.1:5500`).

## Segurança

- Nunca coloque as chaves Gemini ou TMDB no frontend.
- Não envie `.env` ao GitHub nem distribua esse arquivo em ZIPs. Use `.env.example` apenas como modelo sem credenciais.
- Defina `SECRET_KEY` com um valor aleatório longo e exclusivo em produção. Não utilize o valor padrão de desenvolvimento.
- Restrinja `FRONTEND_ORIGIN` às origens realmente utilizadas.
- O SQLite atende à implantação simples com uma instância e disco persistente; para escala horizontal, utilize um banco servidor.

## Verificações locais

Na pasta `backend`, com o ambiente virtual ativado:

```powershell
python -m compileall app
uvicorn app.main:app --reload
```

Acesse `http://127.0.0.1:8000/api/health` e `http://127.0.0.1:8000/docs` para validar a API.


## Títulos assistidos

O recurso "Já assisti" registra, por usuário autenticado, os títulos que ele já assistiu. A marcação é independente dos favoritos e pode ser removida pelo próprio usuário.

Endpoints protegidos por JWT:

- `GET /api/watched`: lista títulos assistidos e seus identificadores (`ids`).
- `POST /api/watched/{title_id}`: marca um título do catálogo como assistido. Requisições repetidas não criam duplicatas.
- `DELETE /api/watched/{title_id}`: remove a marcação do usuário autenticado.

A tabela `watched_titles` é criada automaticamente por `init_db()` e possui restrição única por usuário e título. A atualização é incremental e não apaga as tabelas existentes.


## Listas pessoais

A funcionalidade **Listas** permite que cada usuário salve títulos do catálogo em uma coleção pessoal, separada dos favoritos e dos títulos marcados como assistidos.

Endpoints protegidos por JWT:

- `GET /api/lists`: lista os títulos salvos do usuário autenticado.
- `POST /api/lists/{title_id}`: adiciona um título à lista.
- `DELETE /api/lists/{title_id}`: remove um título da lista.

A interface está disponível em `frontend/listas.html`. Os botões de salvamento também aparecem nos cards do catálogo, nos cards de recomendações e na página de detalhes.


### Conversas com a IA (estrutura inicial)

Rotas protegidas por JWT:

- `POST /api/conversations` — cria uma conversa. Corpo opcional: `{ "title": "Nova conversa" }`.
- `GET /api/conversations` — lista as conversas do usuário autenticado.
- `GET /api/conversations/{id}` — retorna a conversa e suas mensagens em ordem cronológica.
- `POST /api/conversations/{id}/messages` — registra uma mensagem do usuário.
- `POST /api/conversations/{id}/close` — encerra a conversa e impede novas mensagens.

A integração com a Gemini e o registro automático das respostas da IA serão conectados na etapa seguinte.
