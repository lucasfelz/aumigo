# Instituto Aumigo de Livros — Site Institucional

Site institucional para o **Instituto Aumigo de Livros** (Vitória/ES), ONG que vende livros usados para financiar o resgate e cuidado de animais em situação de abandono.

> Projeto Integrador — FAESA 2026/01

---

## Sobre o projeto

A plataforma centraliza em um único endereço tudo que o instituto precisava para ampliar seu alcance digital: catálogo de livros à venda, blog de resgates, processo de adoção, formas de doação e canal de contato — independente de algoritmos de redes sociais.

## Stack

| Camada | Tecnologia |
|---|---|
| Back-end | Python 3 + Flask |
| Banco de dados | SQLite via Flask-SQLAlchemy |
| Templates | Jinja2 com herança via `base.html` |
| Front-end | HTML5 + CSS3 + JavaScript puro |
| Deploy alvo | Railway / Render |

## Estrutura

```
aumigo/
├── app.py                    # Aplicação, rotas, models e seed do banco
├── requirements.txt
├── instance/
│   └── aumigo.db             # Banco SQLite (gerado automaticamente)
├── static/
│   ├── css/main.css          # Estilos (~1200 linhas, tema escuro vinho/amarelo)
│   └── js/main.js            # Nav mobile, scroll reveal, cópia de PIX
└── templates/
    ├── base.html             # Template base (navbar + footer)
    ├── index.html            # Homepage
    ├── loja.html             # Catálogo com filtros por categoria
    ├── blog.html             # Blog de resgates
    ├── adocao.html           # Processo de adoção
    ├── sobre.html            # Institucional
    ├── contato.html          # Formulário de contato
    ├── admin_base.html       # Layout base do admin
    ├── admin_login.html      # Login da área administrativa
    ├── admin_livros.html     # Listagem e gestão do acervo
    └── admin_form.html       # Formulário de cadastro/edição de livros
```

## Instalação e execução local

### Pré-requisitos

- Python 3.10+
- Dependências do sistema (Arch Linux):

```bash
sudo pacman -S python-flask python-flask-sqlalchemy
```

Ou com pip em um virtualenv:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Variáveis de ambiente obrigatórias

Antes de rodar, defina as variáveis de ambiente. Copie o arquivo de exemplo e preencha os valores:

```bash
cp .env.example .env
# edite .env com seus valores reais
```

Ou exporte diretamente no terminal:

```bash
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
export ADMIN_PASSWORD='sua-senha-aqui'
```

> **`ADMIN_PASSWORD` é obrigatório.** A aplicação não inicia sem ele definido.

| Variável | Descrição | Obrigatório |
|---|---|---|
| `ADMIN_PASSWORD` | Senha de acesso ao painel admin | **Sim** |
| `SECRET_KEY` | Chave de assinatura das sessões Flask | Não (mas use uma chave forte em produção) |
| `FLASK_DEBUG` | Ativa debug mode (`1` = ativo) | Não (padrão: `0`) |

### Rodar

```bash
python app.py
```

Acesse em: [http://localhost:5000](http://localhost:5000)

O banco de dados (`instance/aumigo.db`) é criado automaticamente na primeira execução, já populado com os livros de exemplo.

**Nunca commitar `SECRET_KEY` ou `ADMIN_PASSWORD` no repositório.**

## Páginas e rotas

| Rota | Descrição |
|---|---|
| `GET /` | Homepage com destaques, stats e prévia do blog |
| `GET /loja` | Catálogo completo com filtro por categoria |
| `GET /blog` | Histórias de resgate |
| `GET /adocao` | Processo e requisitos de adoção |
| `GET /sobre` | Institucional e valores |
| `GET /contato` | Formulário de contato |
| `GET /admin/login` | Login da área administrativa |
| `GET/POST /admin/livros` | Listagem e gestão do acervo |
| `GET/POST /admin/livros/novo` | Cadastrar novo livro |
| `GET/POST /admin/livros/<id>/editar` | Editar livro |
| `POST /admin/livros/<id>/vendido` | Alternar disponibilidade |
| `POST /admin/livros/<id>/excluir` | Excluir livro |
| `POST /admin/logout` | Encerrar sessão |

## Área administrativa

Acesse em `/admin` (redireciona para login automaticamente).

A área admin permite:
- Cadastrar, editar e excluir livros do acervo
- Marcar livros como vendidos (sem excluí-los)
- Definir livros como destaque (aparecem na homepage)
- Todas as ações são protegidas por autenticação e tokens CSRF

## Segurança

A aplicação passou por análise completa baseada no **OWASP Top 10 (2021)**. Proteções implementadas:

- **CSRF** — token de 256 bits por sessão em todos os formulários POST
- **Brute force** — rate limiting de 5 tentativas por IP em janela de 5 minutos
- **XSS** — dados de usuário nunca interpolados em contexto JavaScript
- **Session fixation** — sessão regenerada após login
- **Debug exposure** — debug mode controlado por variável de ambiente
- **Headers HTTP** — X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy
- **SQL Injection** — SQLAlchemy ORM com queries parametrizadas

Detalhes completos em [`RELATORIO_SEGURANCA.md`](./RELATORIO_SEGURANCA.md).

## Paleta de cores

```
--vinho:       #7B1A2E   cor primária, headers, botões
--amarelo:     #F2C94C   destaque, preços, links ativos
--bg:          #1A0D0F   fundo principal
--bg2:         #251218   fundo de cards e seções alternadas
--text:        #FAF7F2   texto principal
```

## Links do instituto

| Canal | Link |
|---|---|
| Instagram institucional | [@aumigodelivros](https://instagram.com/aumigodelivros) |
| Instagram da loja | [@lojaaumigodelivros](https://instagram.com/lojaaumigodelivros) |
| Bot de compras (Telegram) | [t.me/AumigosDeLivrosBot](https://t.me/AumigosDeLivrosBot) |
| PIX | aumigodelivros@gmail.com |
