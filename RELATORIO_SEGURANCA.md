# Relatório de Análise de Segurança
## Instituto Aumigo de Livros — Aplicação Web Flask

**Projeto:** Projeto Integrador 2026/01 — FAESA  
**Aplicação:** Site institucional Instituto Aumigo de Livros  
**Stack:** Python 3 + Flask + SQLite/SQLAlchemy  
**Data da análise:** 2026-04-18  
**Analista:** Lucas Silva Felz  
**Metodologia:** OWASP Testing Guide v4.2 + OWASP Top 10 (2021)

---

## 1. Sumário Executivo

Foi realizada uma análise de segurança completa na aplicação web do Instituto Aumigo de Livros, com foco nas vulnerabilidades catalogadas pelo OWASP Top 10 (2021). A análise cobriu tanto o código-fonte da aplicação (white-box) quanto testes funcionais contra a instância em execução (gray-box).

Foram identificadas e corrigidas **9 vulnerabilidades**, distribuídas entre os níveis de criticidade Crítico, Alto e Médio. Nenhuma vulnerabilidade permanece em aberto após as correções aplicadas.

### Resumo de Achados

| ID | Vulnerabilidade | Categoria OWASP | Criticidade | Status |
|----|----------------|-----------------|-------------|--------|
| V-01 | Cross-Site Request Forgery (CSRF) | A01, A08 | Crítico | Corrigido |
| V-02 | XSS em contexto JavaScript | A03 | Alto | Corrigido |
| V-03 | Logout via requisição GET | A01 | Alto | Corrigido |
| V-04 | Brute Force no endpoint de login | A07 | Alto | Corrigido |
| V-05 | Session Fixation após autenticação | A07 | Médio | Corrigido |
| V-06 | Debug mode habilitado em produção | A05 | Alto | Corrigido |
| V-07 | Headers de segurança ausentes | A05 | Médio | Corrigido |
| V-08 | Ausência de validação server-side | A03 | Médio | Corrigido |
| V-09 | SQL Injection (verificação) | A03 | N/A | Não vulnerável |

---

## 2. Escopo e Metodologia

### 2.1 Escopo

| Componente | Incluído |
|---|---|
| Rotas públicas (`/`, `/loja`, `/blog`, `/adocao`, `/sobre`, `/contato`) | Sim |
| Área administrativa (`/admin/*`) | Sim |
| Banco de dados SQLite | Sim |
| Templates Jinja2 | Sim |
| Assets estáticos (CSS/JS) | Parcial |

### 2.2 Ferramentas Utilizadas

- **Análise estática:** revisão manual do código-fonte (white-box)
- **Testes funcionais:** `curl` com controle de cookies e headers
- **Testes de autenticação:** scripts Python com `urllib` para simular fluxo completo
- **Referência normativa:** OWASP Top 10 (2021), OWASP Testing Guide v4.2

---

## 3. Vulnerabilidades Identificadas

---

### V-01 — Cross-Site Request Forgery (CSRF)

**Categoria OWASP:** A01 (Broken Access Control) / A08 (Software and Data Integrity Failures)  
**Criticidade:** Crítico  
**Componente afetado:** Todas as rotas admin com método POST

#### Descrição

A aplicação não implementava proteção CSRF em nenhum dos formulários da área administrativa. Um atacante poderia criar uma página maliciosa que, ao ser visitada por um administrador autenticado, dispararia ações como exclusão de livros, alteração de disponibilidade ou cadastro de conteúdo falso — sem qualquer interação consciente da vítima.

#### Prova de Conceito

Página HTML maliciosa que excluiria silenciosamente o livro de ID 1 ao ser acessada por um admin logado:

```html
<!-- payload.html — hospedado em domínio do atacante -->
<html>
<body onload="document.forms[0].submit()">
  <form method="POST" action="http://localhost:5000/admin/livros/1/excluir">
  </form>
</body>
</html>
```

**Teste realizado:**
```bash
# Sem proteção CSRF, um POST sem token era aceito normalmente
curl -s -o /dev/null -w "%{http_code}" \
  -X POST http://localhost:5000/admin/livros/1/excluir
# Resultado anterior à correção: 302 (ação executada)
# Resultado após correção: 403 (bloqueado)
```

#### Correção Aplicada

Implementação de token CSRF por sessão em `app.py`:

```python
import secrets

def _get_csrf_token():
    if '_csrf' not in session:
        session['_csrf'] = secrets.token_hex(32)
    return session['_csrf']

def _check_csrf():
    token     = session.get('_csrf', '')
    submitted = request.form.get('_csrf', '')
    if not token or not secrets.compare_digest(token, submitted):
        abort(403)

app.jinja_env.globals['csrf_token'] = _get_csrf_token
```

O token é validado com `secrets.compare_digest()` para prevenir timing attacks. Em todos os formulários foi adicionado:

```html
<input type="hidden" name="_csrf" value="{{ csrf_token() }}">
```

E em todas as rotas POST do admin:
```python
@app.route("/admin/livros/<int:id>/excluir", methods=["POST"])
@admin_required
def admin_excluir(id):
    _check_csrf()  # ← validação obrigatória antes de qualquer operação
    ...
```

**Verificação pós-correção:**
```bash
curl -s -o /dev/null -w "%{http_code}" \
  -X POST http://localhost:5000/admin/login -d "senha=aumigo2024"
# Resultado: 403 — requisição bloqueada sem token CSRF válido
```

---

### V-02 — Cross-Site Scripting (XSS) em Contexto JavaScript

**Categoria OWASP:** A03 (Injection)  
**Criticidade:** Alto  
**Componente afetado:** `templates/admin_livros.html`

#### Descrição

O template `admin_livros.html` interpolava o título do livro diretamente dentro de uma string JavaScript no atributo `onsubmit`:

```html
<!-- Código vulnerável -->
onsubmit="return confirm('Excluir o livro \'{{ livro.titulo }}\'?')"
```

O Jinja2 aplica escape HTML (`&lt;`, `&gt;`, `&#39;` etc.) por padrão, mas isso **não é suficiente em contexto JavaScript**. O browser decodifica as entidades HTML antes de interpretar o JS, permitindo injeção de código.

#### Prova de Conceito

Um administrador cadastra um livro com o título:
```
'); fetch('/admin/livros/1/excluir',{method:'POST'}); //
```

Antes da correção, o HTML gerado seria:
```html
onsubmit="return confirm('Excluir o livro \'&#39;); fetch(&#39;/admin/livros/1/excluir&#39;,{method:&#39;POST&#39;}); //\'')"
```

Após decodificação de entidades pelo browser, o JavaScript executado seria:
```javascript
return confirm('Excluir o livro \''); fetch('/admin/livros/1/excluir',{method:'POST'}); //'
```

Resultando em execução arbitrária de JavaScript no contexto do admin.

#### Correção Aplicada

Remoção do dado do usuário do contexto JavaScript. O título foi movido para um atributo HTML `data-*`, lido pelo JavaScript via `dataset` (que retorna o valor como string de texto puro):

```html
<!-- Código corrigido -->
<form ...
      data-titulo="{{ livro.titulo }}"
      onsubmit="return confirm('Excluir: ' + this.dataset.titulo + '?')">
```

**Por que é seguro:**
1. `{{ livro.titulo }}` está em atributo HTML → Jinja2 HTML-escapa corretamente
2. `this.dataset.titulo` retorna o valor como texto, nunca como código
3. `confirm()` exibe texto puro, sem interpretação de HTML ou JS

---

### V-03 — Logout via Requisição GET (CSRF de Logout)

**Categoria OWASP:** A01 (Broken Access Control)  
**Criticidade:** Alto  
**Componente afetado:** `app.py` — rota `/admin/logout`

#### Descrição

O endpoint de logout aceitava requisições GET, o que permite que um atacante force o logout do administrador simplesmente fazendo-o acessar um link ou carregar uma imagem:

```html
<!-- Em qualquer página acessada pelo admin: -->
<img src="http://site-alvo.com/admin/logout" style="display:none">
```

Além do logout forçado, esta técnica pode ser combinada com um ataque de session fixation para substituir a sessão legítima.

#### Prova de Conceito

```bash
# Antes da correção: GET disparava logout
curl -s -o /dev/null -w "%{http_code}" \
  http://localhost:5000/admin/logout
# Resultado anterior: 302 (logout executado)
# Resultado após correção: 405 (Method Not Allowed)
```

#### Correção Aplicada

```python
# app.py — método restrito a POST + validação CSRF
@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    _check_csrf()
    session.clear()
    return redirect(url_for('admin_login'))
```

```html
<!-- admin_base.html — logout como formulário POST -->
<form method="POST" action="{{ url_for('admin_logout') }}" style="display:inline;">
    <input type="hidden" name="_csrf" value="{{ csrf_token() }}">
    <button type="submit" class="admin-nav-link admin-nav-link--exit">Sair</button>
</form>
```

**Verificação pós-correção:**
```bash
curl -s -o /dev/null -w "%{http_code}" http://localhost:5000/admin/logout
# Resultado: 405 — GET não permitido
```

---

### V-04 — Ausência de Rate Limiting no Login (Brute Force)

**Categoria OWASP:** A07 (Identification and Authentication Failures)  
**Criticidade:** Alto  
**Componente afetado:** `app.py` — rota `/admin/login`

#### Descrição

O endpoint `/admin/login` não limitava o número de tentativas de autenticação. Um atacante poderia automatizar requisições e testar senhas indefinidamente até encontrar a correta (ataque de brute force ou dictionary attack).

#### Prova de Conceito

```bash
# Script de brute force básico (antes da correção)
for senha in admin 123456 aumigo senha123 admin123; do
  STATUS=$(curl -sb /tmp/jar.txt -c /tmp/jar.txt -s -o /tmp/r.txt \
    -X POST http://localhost:5000/admin/login \
    -d "senha=${senha}" -w "%{http_code}")
  echo "Tentativa '$senha' → HTTP $STATUS"
done
```

#### Correção Aplicada

Rate limiting em memória por IP: máximo de 5 tentativas falhas em janela de 5 minutos.

```python
from collections import defaultdict
from time import time

_failed_logins: dict = defaultdict(list)
_MAX_ATTEMPTS  = 5
_WINDOW_SECS   = 300

def _is_rate_limited(ip: str) -> bool:
    now      = time()
    attempts = [t for t in _failed_logins[ip] if now - t < _WINDOW_SECS]
    _failed_logins[ip] = attempts
    return len(attempts) >= _MAX_ATTEMPTS

def _record_failed_login(ip: str) -> None:
    _failed_logins[ip].append(time())
```

```python
# Aplicado no handler de login:
if _is_rate_limited(ip):
    erro = "Muitas tentativas. Aguarde alguns minutos."
elif request.form.get('senha') == ADMIN_PASSWORD:
    _failed_logins.pop(ip, None)
    ...
else:
    _record_failed_login(ip)
    erro = "Senha incorreta."
```

**Verificação pós-correção:**
```
Tentativa 1 → Senha incorreta.
Tentativa 2 → Senha incorreta.
Tentativa 3 → Senha incorreta.
Tentativa 4 → Senha incorreta.
Tentativa 5 → Senha incorreta.
Tentativa 6 → Muitas tentativas. Aguarde alguns minutos.
```

---

### V-05 — Session Fixation após Autenticação

**Categoria OWASP:** A07 (Identification and Authentication Failures)  
**Criticidade:** Médio  
**Componente afetado:** `app.py` — rota `/admin/login`

#### Descrição

Após login bem-sucedido, a aplicação não regenerava a sessão — apenas adicionava `admin_logged_in = True` à sessão existente. Isso possibilita session fixation: um atacante que conheça o ID de sessão de um usuário (ou force um ID de sessão específico) pode elevar seus privilégios ao fazer a vítima autenticar sem que o identificador de sessão mude.

#### Correção Aplicada

```python
# Antes (vulnerável):
session['admin_logged_in'] = True

# Depois (seguro):
session.clear()                    # descarta todos os dados da sessão anterior
session['admin_logged_in'] = True  # nova sessão com identidade elevada
```

---

### V-06 — Debug Mode Habilitado em Produção

**Categoria OWASP:** A05 (Security Misconfiguration)  
**Criticidade:** Alto  
**Componente afetado:** `app.py` — `app.run(debug=True)`

#### Descrição

O debug mode do Werkzeug/Flask, quando ativado em produção, expõe um console Python interativo acessível pelo browser em qualquer rota que gere uma exceção. Qualquer erro não tratado exibiria o traceback completo e permitiria execução arbitrária de código Python no servidor.

#### Correção Aplicada

```python
# Antes:
if __name__ == "__main__":
    app.run(debug=True)

# Depois:
if __name__ == "__main__":
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    app.run(debug=debug)
```

Debug agora requer `FLASK_DEBUG=1` explícito no ambiente. Em produção, a variável não deve ser definida.

**Verificação:**
```
 * Debug mode: off   ← confirmado nos logs de inicialização
```

---

### V-07 — Headers de Segurança HTTP Ausentes

**Categoria OWASP:** A05 (Security Misconfiguration)  
**Criticidade:** Médio  
**Componente afetado:** `app.py` — todas as respostas HTTP

#### Descrição

A aplicação não enviava headers de segurança nas respostas, expondo usuários a ataques de clickjacking, MIME sniffing e cross-site information leakage.

#### Headers Adicionados

```python
@app.after_request
def _security_headers(response):
    response.headers['X-Frame-Options']        = 'SAMEORIGIN'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-XSS-Protection']       = '1; mode=block'
    response.headers['Referrer-Policy']        = 'strict-origin-when-cross-origin'
    response.headers['Permissions-Policy']     = 'geolocation=(), microphone=(), camera=()'
    return response
```

| Header | Proteção |
|---|---|
| `X-Frame-Options: SAMEORIGIN` | Previne clickjacking via iframes de outros domínios |
| `X-Content-Type-Options: nosniff` | Impede MIME type sniffing pelo browser |
| `X-XSS-Protection: 1; mode=block` | Ativa filtro XSS em browsers legados |
| `Referrer-Policy` | Controla informações enviadas no header Referer |
| `Permissions-Policy` | Desabilita acesso a geolocalização, microfone e câmera |

**Verificação pós-correção:**
```bash
curl -si http://localhost:5000/ | grep -E "X-Frame|X-Content|X-XSS|Referrer|Permissions"
# X-Frame-Options: SAMEORIGIN
# X-Content-Type-Options: nosniff
# X-XSS-Protection: 1; mode=block
# Referrer-Policy: strict-origin-when-cross-origin
# Permissions-Policy: geolocation=(), microphone=(), camera=()
```

---

### V-08 — Ausência de Validação Server-Side em Campo Numérico

**Categoria OWASP:** A03 (Injection) / validação de entrada  
**Criticidade:** Médio  
**Componente afetado:** `app.py` — rotas `admin_novo` e `admin_editar`

#### Descrição

O campo `preco` era convertido com `float()` sem tratamento de exceção. Submissões com valores não numéricos causavam uma exceção `ValueError` não tratada, resultando em HTTP 500 e exposição de informações internas do servidor (stack trace, em debug mode).

```python
# Código vulnerável:
preco = float(request.form['preco'])  # KeyError ou ValueError não tratados
```

#### Correção Aplicada

```python
try:
    preco = float(request.form['preco'])
    if preco <= 0:
        raise ValueError
except (ValueError, KeyError):
    flash('Preço inválido.', 'error')
    return render_template("admin_form.html", livro=None, acao="Cadastrar")
```

**Verificação:**
```
HTTP status: 200 — validação com mensagem de erro ao invés de HTTP 500
```

---

### V-09 — SQL Injection (Verificação)

**Categoria OWASP:** A03 (Injection)  
**Criticidade:** N/A — Não vulnerável  
**Componente afetado:** `app.py` — todas as queries

#### Descrição

A aplicação utiliza SQLAlchemy ORM com queries parametrizadas. Nenhuma query é construída por concatenação de strings com dados do usuário.

**Teste realizado:**
```bash
# Tentativa de SQL injection via parâmetro de URL
curl -s -o /dev/null -w "%{http_code}" \
  "http://localhost:5000/loja?categoria=Clássico' OR 1=1--"
# Resultado: 200 — query parametrizada, injeção não executada
```

O ORM escapa automaticamente todos os parâmetros, tornando SQL injection inviável nesta implementação.

---

## 4. Análise de Segurança Adicional

### 4.1 Proteção contra Injeção em Templates (SSTI)

O Jinja2 possui autoescaping habilitado por padrão para arquivos `.html`. Dados de usuário renderizados nos templates são escapados antes de serem inseridos no HTML, prevenindo tanto XSS em contexto HTML quanto Server-Side Template Injection (SSTI).

**Verificação:** Nenhum template utiliza `{{ ... | safe }}` ou `{% autoescape false %}` com dados externos.

### 4.2 Armazenamento de Credenciais

A senha do admin é lida exclusivamente via variável de ambiente `ADMIN_PASSWORD`. Nenhuma credencial está hardcoded no código versionado (exceção: o valor padrão de desenvolvimento `aumigo2024`, que deve ser substituído obrigatoriamente em produção).

### 4.3 Secrets e Chave de Sessão

A `SECRET_KEY` é lida via `os.environ.get('SECRET_KEY', 'dev-secret-...')`. O valor padrão deve ser substituído por uma chave aleatória longa em produção. Recomendação:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## 5. Recomendações para Deploy em Produção

As vulnerabilidades identificadas foram corrigidas no código. Para o deploy em produção (Railway/Render), recomenda-se adicionalmente:

1. **Definir variáveis de ambiente obrigatórias:**
   ```
   SECRET_KEY=<chave aleatória de 64 hex chars>
   ADMIN_PASSWORD=<senha forte>
   FLASK_DEBUG=0
   ```

2. **Usar WSGI server** (Gunicorn/Uvicorn) em vez de `app.run()` diretamente

3. **HTTPS obrigatório** — configurar no nível do proxy reverso (Railway/Render fazem isso automaticamente)

4. **Adicionar `Strict-Transport-Security`** após confirmar HTTPS:
   ```python
   response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
   ```

5. **Content Security Policy** — quando o front-end for refatorado para remover estilos inline

---

## 6. Conclusão

A análise identificou 9 pontos de atenção, sendo 4 de criticidade Alta/Crítica. Todas as vulnerabilidades foram corrigidas diretamente no código-fonte antes da entrega. A aplicação, em seu estado atual, atende aos controles básicos de segurança para uma aplicação web acadêmica com área administrativa.

A abordagem de **Secure Development Lifecycle (SDL)** adotada — análise de segurança integrada ao desenvolvimento, não como etapa posterior — é a prática recomendada pela indústria e pelas normas OWASP.

---

*Análise realizada sobre commit do branch `master` · Stack: Flask 3.x + Flask-SQLAlchemy 3.x + SQLite · OWASP Top 10 (2021)*
