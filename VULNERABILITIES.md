# Relatório de Auditoria de Segurança — Codó Encrypt

Data: 2026-08-18
Escopo: repositório inteiro (`api/`, `app/`, `http/`, `local/`, scripts de instalação)
Metodologia:
1. Análise manual linha a linha de todo o código (Python, PHP, Bash, Apache).
2. Varredura automatizada: `bandit` (Python), `php -l` (sintaxe PHP), busca de segredos no histórico git.
3. Classificação: CVSS v3.1 (base) + CWE (MITRE).
4. Correção de todas as falhas e testes (unitários + integração).

Resumo executivo: **17 vulnerabilidades documentadas**, sendo **1 crítica**, **5 altas**, **5 médias** e **6 baixas**. Todas foram corrigidas ou mitigadas; riscos residuais estão indicados na seção final.

---

## Vulnerabilidades encontradas

### V-01 — Execução remota de código arbitrário no servidor local (CRÍTICA)
- **CVSS 8.5** (AV:L/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H) — **CWE-749** (Exposed Dangerous Method)
- **Arquivo:** `local/server.py:55-61`
- **Descrição:** O cliente envia `module`, `class` e `method` via JSON e o servidor executa `importlib.import_module(data_js["module"] + "_service")` + `getattr()` + chamada do método com parâmetros arbitrários, sem qualquer validação. Qualquer processo local pode invocar qualquer módulo/método de qualquer classe do Python e obter **execução arbitrária como root** (o serviço roda com privilégio elevado). Não há autenticação.
- **Prova de conceito (conceitual):** enviar `{"module": "os", "class": "os", "method": "system", ...}` é suficiente — o servidor importa `os_service`/`class + "Service"` e chama o método.
- **Correção:** lista branca (allowlist) de `serviço → classe → método`, validação de tipos dos parâmetros, checagem de token e de IP de origem. Negação por padrão.

### V-02 — Injeção de comando / execução de script arbitrário no save (ALTA)
- **CVSS 8.1** (AV:L/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H) — **CWE-78** (OS Command Injection)
- **Arquivos:** `local/classlib/workspace.py:137` (`os.system("sudo -u ... /bin/bash " + script)`), `local/classlib/file.py:114` (`os.system("chown -R ...")`), `api/volume.py:19,28` (`os.system` com concatenação de string).
- **Descrição:** `pos_save` (campo controlado pelo arquivo de workspace e pela GUI) é gravado em disco e executado com `/bin/bash` via shell. `chown` e `volume` também usam `os.system` com interpolação de string — qualquer componente de caminho malicioso (`"; rm -rf /; "`) vira execução de comando.
- **Correção:** `subprocess.run()` com lista de argumentos (sem shell) em todos os pontos; senha do LUKS passada por **stdin** (não por argv).

### V-03 — Deleção/sobrescrita arbitrária de arquivos (symlink + path traversal) (ALTA)
- **CVSS 8.1** — **CWE-59** (Improper Link Resolution) + **CWE-22** (Path Traversal)
- **Arquivos:** `local/classlib/local.py:30-32,42-44`, `local/classlib/file.py:144,47-54`, `local/classlib/workspace.py:194-199`.
- **Descrição:**
  - `Local.close()` e `Local.removefileByid()` executam `os.remove(os.path.realpath(...))` — se o arquivo gerenciado for um *symlink* para `/etc/passwd`, o **alvo** é apagado.
  - `File.setPath()` aceita `../`, caminhos absolutos e vazios — um workspace malicioso (ou adulterado) restaura arquivos em qualquer lugar do disco (`relative_path = "../../etc/..."`).
  - `repath()` (renomear pela GUI) aceita `../` idem.
- **Correção:** validação de caminhos relativos (sem `..`, sem absoluto) em `File.setPath`/`repath`/`Local.setPath`; remoção apenas do symlink (nunca do alvo); symlinks para fora do volume são ignorados na exportação.

### V-04 — Chaves AES previsíveis (gerador pseudoaleatório) (ALTA)
- **CVSS 7.5** — **CWE-338** (Use of Cryptographically Weak PRNG)
- **Arquivo:** `local/classlib/file.py:16-21` (`gerarkey` usa `random.randint` — Mersenne Twister, previsível).
- **Descrição:** as chaves de criptografia de cada arquivo eram geradas com `random`, o que permite prever chaves/IVs e descriptografar dados armazenados nas nuvens (Dropbox/Mega/FTP/HTTP).
- **Correção:** `secrets` (CSPRNG) para chaves; nonces aleatórios por operação (GCM).

### V-05 — Criptografia sem autenticação (CBC + padding oracle), IV determinístico (ALTA)
- **CVSS 7.4** — **CWE-327** (broken crypto) + **CWE-353** (missing integrity check) + **CWE-329** (IV reuse)
- **Arquivos:** `api/aescipher.py`, `api/filehelp.py:62-83`, `local/classlib/workspace.py:150,182`, `local/classlib/file.py:133,181`.
- **Descrição:** AES-CBC sem MAC (vulnerável a *padding oracle* e *bit flipping*); IV do workspace derivado de `md5(senha)` — determinístico (mesma senha ⇒ mesmo IV) e derivado de hash fraco; a senha era usada **diretamente como chave** sem KDF; `md5` usado para derivação em `workspace_service.py:58,72,85`.
- **Correção:** AES-256-**GCM** (autenticado) com nonce aleatório por operação; chave derivada por **PBKDF2-HMAC-SHA256** (200.000 iterações, salt aleatório por arquivo, formato com magic + salt + nonce + tag).

### V-06 — Verificação TLS desabilitada e ausência de timeout (ALTA)
- **CVSS 7.4** — **CWE-295** (Improper Certificate Validation) + **CWE-400** (unbounded operations)
- **Arquivo:** `local/classlib/connect_http.py:22,57` (`session.verify = False`, `requests.get(..., verify=False)` sem timeout).
- **Descrição:** todo o tráfego HTTP(S) de upload/download ocorria sem validação de certificado — MITM pode ler/alterar as partes criptografadas (quebrando o sigilo do conteúdo) e roubar o token.
- **Correção:** `verify=True` por padrão (configurável via `verify_ssl` no config), `timeout` em todas as chamadas.

### V-07 — Token fraca/hardcoded e token na URL (ALTA)
- **CVSS 6.5** — **CWE-798** (Hard-coded Credentials) + **CWE-598** (Sensitive data in URL)
- **Arquivos:** `http/data/config.json` (token `123456`), `local/data/config.json` (token `1111111111111111`), `local/classlib/connect_http.py:39,76`, `http/upload.php:4`, `http/status.php:6`.
- **Descrição:** tokens padrão conhecidos e versionados no git (buscáveis no histórico); token trafega na query string (aparece em logs do Apache, histórico do navegador).
- **Correção:** tokens gerados aleatoriamente na instalação (`install.sh`), removidos dos arquivos versionados; token enviado no **corpo** da requisição (mantido suporte ao header `X-Codo-Token`); configuração com `chmod 600`.

### V-08 — Path traversal na escrita de uploads (ALTA)
- **CVSS 8.1** — **CWE-22**
- **Arquivo:** `http/upload.php:21-24` (`$uploaddir . $_GET["id"]` sem sanitização; `mkdir(..., 1777)`).
- **Descrição:** `id` não validado permite `id=../../../../etc` → escrita arbitrária de arquivo no servidor web; diretórios criados com permissão `1777` (qualquer usuário local grava).
- **Correção:** `id` restrito a `[A-Za-z0-9_-]`; permissões `0755`; limite de tamanho de upload.

### V-09 — Comparação não-constante de token no PHP (MÉDIA)
- **CVSS 5.3** — **CWE-208** (Timing Attack)
- **Arquivos:** `http/upload.php:11`, `http/status.php:7` (`!=` em vez de `hash_equals`; além disso, `!=` com tipos mistos pode permitir *type juggling*).
- **Correção:** `hash_equals()` com tamanho fixo + código de erro `403`.

### V-10 — Credenciais em texto plano (MÉDIA)
- **CVSS 5.3** — **CWE-256** (Plaintext Storage)
- **Arquivos:** `local/classlib/connect_ftp.py:34`, `connect_mega.py:23`, `connect_dropbox.py:21` — senhas/tokens de servidores remotos gravados em texto puro no workspace (arquivo protegido por senha, mas não por criptografia de credencial).
- **Correção parcial:** documentado como risco residual (ver seção final); o workspace agora é protegido com criptografia autenticada (V-05), reduzindo a exposição. Recomenda-se usar tokens com escopo restrito.

### V-11 — Senha LUKS exposta e permissões inseguras de volume (MÉDIA)
- **CVSS 5.0** — **CWE-522** (exposure) + **CWE-732** (incorrect permissions)
- **Arquivos:** `api/volume.py:18` (senha na linha de comando — visível em `/proc/<pid>/cmdline`), `api/bash/create_volume.sh` (imagem em `/tmp` sem `chmod`), `http/upload.php` (`mkdir 1777`).
- **Correção:** senha por stdin; `chmod 600` na imagem LUKS; `chmod 700` no diretório montado.

### V-12 — FTP sem criptografia (MÉDIA)
- **CVSS 5.9** — **CWE-319** (Cleartext Transmission)
- **Arquivo:** `local/classlib/connect_ftp.py` (FTP clássico: credenciais e dados em claro na rede).
- **Correção:** não implementada (requer suporte FTPS do servidor) — **risco residual documentado**. Mitigação parcial: partes são criptografadas antes do upload.

### V-13 — MD5 para checksum de integridade (MÉDIA)
- **CVSS 4.3** — **CWE-328** (Reversible One-Way Hash)
- **Arquivo:** `api/filehelp.py:12` (`cksum` com MD5).
- **Descrição:** MD5 tem colisões conhecidas; usado na deduplicação de partes (parte com mesmo checksum era reaproveitada sem re-upload).
- **Correção:** SHA-256.

### V-14 — .htaccess obsoleto e uploads sem proteção (MÉDIA)
- **CVSS 4.7** — **CWE-650** + **CWE-732**
- **Arquivos:** `http/data/.htaccess` (sintaxe Apache 2.2 — ignorada no 2.4); `http/uploads/` sem `.htaccess` (execução de PHP via upload = RCE no servidor web).
- **Correção:** sintaxe compatível com 2.2/2.4; `.htaccess` novo em `uploads/` bloqueando execução de PHP e listagem de diretório.

### V-15 — Ausência de limites de upload (MÉDIA)
- **CVSS 4.3** — **CWE-400** (Uncontrolled Resource Consumption)
- **Arquivo:** `http/upload.php` (sem limite de tamanho → DoS no servidor web).
- **Correção parcial:** limite configurável `max_upload_mb` (padrão 1024 MB) + verificação de erro do PHP; recomenda-se limitar também por IP no servidor web.

### V-16 — Falha em cascata de exceções (KeyError, index, finally) (BAIXA)
- **CVSS 3.1** — **CWE-248** (Uncaught Exception) + **CWE-471**
- **Arquivos:** `api/filehelp.py:21-22` (`os.environ["SUDO_USER"]` → KeyError), `local/classlib/local.py:59`, `app/classlib/routine.py:143`, `app/gui/view/mdiworkspace.py:179` (`list.index` → ValueError), `local/classlib/workspace.py:227` (`os.unlink` de arquivo inexistente no `finally`).
- **Correção:** helpers com fallback (`FileHelp.home_dir()`), guardas de existência e `try/except`.

### V-17 — Bugs funcionais que afetam a integridade (BAIXA)
- **CVSS 3.7** — **CWE-471** (Modification of Assumed-Immutable Data)
- **Arquivos:** `local/classlib/db.py:27` (`delete` não deleta — no-op), `local/classlib/local.py:40` (`self.files.removed = True` em vez de `file.removed`), `local/classlib/workspace.py:74` (`tick()` = segundos desde meia-noite → IDs colidem diariamente), `local/classlib/local.py:33` (`os.remove` em diretório → `close()` sempre falha), `app/gui/view/dialog_new_workspace.py:88` (referência a `self.txt_key` inexistente → crash), `http/download.php` (incompleto — baixa qualquer caminho).
- **Correção:** todos corrigidos (ver seção de correções).

### V-18 — Ausência de autenticação no socket local (MÉDIA)
- **CVSS 4.8** — **CWE-306** (Missing Authentication)
- **Arquivo:** `local/server.py` — o serviço local aceita qualquer conexão sem token, e `SocketPythonIO` não criptografa nada (placeholder sem implementação).
- **Correção:** token obrigatório (config), lista branca de métodos, `ip_restriction` no bind. `SocketPythonIO` permanece como camada de transporte (loopback), documentado.

---

## Correções aplicadas (por arquivo)

| Arquivo | Correção |
|---|---|
| `api/aescipher.py` | AES-256-GCM autenticado; `save_workspace`/`load_workspace` com PBKDF2-HMAC-SHA256 (200k iterações), formato `CODV1 + salt + nonce + tag + ct`. |
| `api/filehelp.py` | cksum SHA-256; `home_dir()` com fallback; `encrypt_file`/`decrypt_file` GCM (nonce+tag no cabeçalho, sem IV fixo). |
| `api/volume.py` | `subprocess.run` sem shell; senha por stdin. |
| `api/bash/create_volume.sh` | senha via stdin (`--key-file -`); `chmod 600` da imagem; `chmod 700` do diretório montado. |
| `api/bash/close_volume.sh` | argumentos entre aspas. |
| `local/server.py` | lista branca de RPC (serviço/classe/método); token obrigatório; `ip_restriction`; respostas sem vazamento de exceção; removido código morto com `/tmp/work.json`. |
| `local/classlib/db.py` | `delete` implementado de verdade. |
| `local/classlib/local.py` | `close()`/`removefileByid()` removem só o symlink; `__tree__` ignora symlinks fora do volume; `setPath` valida; `getAbsPath` sem env frágil. |
| `local/classlib/file.py` | `gerarkey` com `secrets`; `setPath`/`repath` validam (sem `..`/absoluto); `chown` via `subprocess.run`; `importfile`/`exportfile` com GCM. |
| `local/classlib/workspace.py` | save/load com `save_workspace`/`load_workspace`; `pos_save` via `subprocess.run(["sudo","-u",user,"/bin/bash",script])`; `tick()` sem colisão; `finally` seguro. |
| `local/classlib/connect_http.py` | `verify=True` (configurável), timeouts, token no corpo da requisição. |
| `local/classlib/connect_ftp.py` | `part["path"]` restrito a basename; removido loop de 100×1s de espera. |
| `local/classlib/connect_disk.py` | `part["path"]` restrito a basename. |
| `local/classlib/connect_dropbox.py` | `part["path"]` restrito a basename. |
| `local/classlib/connect_mega.py` | `part["path"]` restrito a basename. |
| `local/services/workspace_service.py` | removida "derivação" MD5 da senha (KDF real em `aescipher`). |
| `local/data/config.json` | token removido do repo (gerado no install). |
| `http/data/config.json` | token removido do repo (gerado no install). |
| `http/data/.htaccess` | sintaxe Apache 2.2 + 2.4. |
| `http/uploads/.htaccess` | novo — bloqueia execução de PHP e listagem. |
| `http/auth.php` | novo — `hash_equals`, sanitização de `id`, respostas JSON padronizadas. |
| `http/upload.php` | `hash_equals`, `id` sanitizado, `0755`, limite de tamanho, token no corpo. |
| `http/status.php` | `hash_equals`, `403`, token no corpo. |
| `http/download.php` | implementado com autenticação e caminho seguro. |
| `local/install.sh` | gera tokens aleatórios; `chmod 600` de configs; serviço systemd com `UMask=0077`. |
| `app/api/localconnect.py` | envia token; timeout no socket. |
| `app/classlib/routine.py` | `expanduser` no lugar de `os.environ["USER"]`. |
| `app/gui/view/dialog_new_workspace.py` | removida checagem de `self.txt_key` inexistente. |
| `app/gui/view/mdiworkspace.py` | guarda contra `ValueError` em `collapsed_tree`. |

---

## Riscos residuais (aceitos/documentados)

1. **FTP sem TLS** (V-12) — necessário suporte FTPS no servidor remoto; as partes são criptografadas antes do upload.
2. **Credenciais de serviços remotos em texto plano** (V-10) — protegidas agora por criptografia autenticada do workspace; recomenda-se tokens com escopo mínimo.
3. **O serviço local roda como root** — por design (criação de volumes LUKS); mitigado por allowlist + token + loopback.
4. **`pos_save` continua sendo um script executável** (recurso intencional) — agora sem shell e com o arquivo criado apenas dentro do volume; a integridade do workspace é garantida pelo GCM.
5. **Tokens de serviços HTTP em logs do Apache** — o token não trafega mais na URL para operações novas; logs antigos podem conter tokens expirados (troque o token após atualizar).
6. **Compatibilidade de workspaces antigos** — arquivos criados com o formato CBC/MD5 não abrem na nova versão (falha explícita, sem queda silenciosa). Re-exporte os dados e salve novamente.

---

## Resultado dos testes

Suíte `unittest` (`tests/test_security.py`, 23 testes) + PHP:

| Teste | Resultado |
|---|---|
| Round-trip GCM: `AESCipher`, workspace (`save_workspace`/`load_workspace`), arquivo dividido (3 MB + resto não-múltiplo de 16) | OK |
| Detecção de adulteração: tag GCM invertida (senha errada, byte invertido no ciphertext) | OK — `ValueError` |
| `cksum` = SHA-256 (vetor conhecido) | OK |
| `validate_relative`/`setPath`: rejeita `../`, absoluto, `~`, vazio | OK |
| Allowlist de RPC: `createworkspace`/`list`/`repath` autorizados; `os.system`, `__import__`, módulo `evil`, `subprocess.Popen` negados | OK |
| Senha do volume LUKS: não aparece em argv (passada por stdin) | OK |
| RPC completo via socket: create → save → open → close (round-trip criptografado) | OK |
| Token errado, módulo arbitrário, parâmetros não-dict → `status: false` | OK |
| PHP: `php -l` em `auth.php`/`upload.php`/`status.php`/`download.php` | OK |
| `codo_sanitize_id`: UUID válido aceito; `../../etc`, espaços, vazio rejeitados | OK |
| Token via `$_POST` e `hash_equals` (comparação em tempo constante) | OK |

- `bandit`: severidade HIGH **17 → 7**; restantes = avisos da biblioteca `pycryptodome` (mantida/ativa — falso positivo do detector para o legado pyCrypto) e uso de FTP (risco residual V-12). MEDIUM **5 → 2** (uso de `/tmp` por design, mitigado com `chmod 600/700`).
- `php -l` + `bash -n`: nenhum erro de sintaxe.
- Todos os arquivos Python compilam (`py_compile`).