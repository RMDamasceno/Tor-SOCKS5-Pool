# 03. Protocolo SOCKS5

## 1. Fronteira do protocolo

O Dispatcher implementa SOCKS5 sobre TCP. Ele não é um proxy HTTP e não interpreta métodos HTTP, cabeçalhos, cookies, URLs ou mensagens TLS.

A conexão SOCKS representa um túnel TCP até um destino. A aplicação cliente continua responsável pelo protocolo que trafega dentro do túnel.

## 2. Autenticação cliente para Dispatcher

O cliente local negocia SOCKS5 sem autenticação:

1. Cliente envia versão SOCKS5 e lista de métodos.
2. Dispatcher verifica a versão.
3. Dispatcher seleciona o método `0x00` quando oferecido.
4. Dispatcher responde `05 00`.
5. Cliente envia a solicitação SOCKS5.

Se o cliente não oferecer o método sem autenticação, o Dispatcher responde `05 FF` e encerra a sessão.

O listener local não solicita usuário e senha ao cliente. A proteção atual depende do bind de loopback publicado pelo Docker.

## 3. Comandos aceitos

| Código | Comando | Estado |
|---:|---|---|
| `0x01` | CONNECT | Implementado |
| `0x02` | BIND | Rejeitado |
| `0x03` | UDP ASSOCIATE | Rejeitado |

`parse_request_packet()` aceita somente CONNECT. Para outros comandos, retorna erro SOCKS `0x07`.

## 4. Tipos de endereço

O parser aceita:

| ATYP | Tipo | Implementação |
|---:|---|---|
| `0x01` | IPv4 | Aceito |
| `0x03` | Nome de domínio | Aceito |
| `0x04` | IPv6 | Aceito no protocolo |

O suporte do parser a IPv6 não assegura que todos os destinos, exits Tor ou redes de destino aceitem IPv6. A conectividade final depende da rede Tor e do destino.

O parser valida o tamanho do pacote, o campo reservado, o tipo de endereço e a porta diferente de zero.

## 5. Resolução DNS

Quando o cliente envia um nome de domínio no campo `ATYP=0x03`, o Dispatcher encaminha o pacote SOCKS original ao Tor. O Dispatcher não resolve o hostname localmente.

Prefira `socks5h://` em clientes que diferenciam resolução local e remota.

Se a aplicação resolver o domínio antes de chamar o SOCKS e enviar um endereço IP, a consulta DNS já ocorreu fora do túnel. O Dispatcher não intercepta consultas DNS do sistema operacional.

O proxy não é um mecanismo global contra vazamento DNS. O comportamento depende do cliente e da forma como ele usa SOCKS.

## 6. Autenticação Dispatcher para Tor

Para cada conexão cliente, o Dispatcher gera:

- username aleatório com 24 caracteres alfanuméricos;
- password aleatória com 24 caracteres alfanuméricos.

O Dispatcher conecta ao SOCKSPort do backend e negocia o método `0x02`, username/password, conforme RFC 1929.

As credenciais são enviadas ao Tor selecionado. O `torrc` ativa `IsolateSOCKSAuth`, permitindo ao Tor separar streams de credenciais diferentes em grupos de isolamento distintos.

As credenciais não são as credenciais do usuário da aplicação e não são persistidas em arquivo.

## 7. Encaminhamento

Depois da autenticação upstream:

1. O Dispatcher encaminha ao Tor o pacote CONNECT recebido do cliente.
2. Aguarda a resposta SOCKS do Tor.
3. Devolve essa resposta ao cliente.
4. Se a resposta indicar sucesso, inicia duas tarefas assíncronas de cópia:
   - cliente para Tor;
   - Tor para cliente.
5. Mantém o túnel até o encerramento dos dois fluxos ou falha de socket.

O Dispatcher não termina TLS. Em uma conexão HTTPS, os bytes TLS passam pelo túnel sem descriptografia pelo Dispatcher.

## 8. Semântica da sessão

O balanceamento ocorre uma vez por conexão TCP SOCKS, depois que a solicitação CONNECT é lida.

Uma sessão SOCKS carrega uma conexão TLS, uma sessão HTTP keep-alive ou outro protocolo TCP. O Dispatcher não enxerga os limites de requisições HTTP. Requisições HTTP sucessivas no mesmo túnel permanecem associadas ao mesmo backend.

Para uma nova seleção de backend, o cliente precisa abrir uma nova conexão SOCKS TCP.

## 9. Códigos de resposta usados

| Código | Nome SOCKS5 | Uso observado no código |
|---:|---|---|
| `0x00` | Succeeded | Resposta de sucesso do Tor |
| `0x01` | General SOCKS server failure | Falha inesperada do Dispatcher |
| `0x02` | Connection not allowed by ruleset | Porta de destino zero no parser |
| `0x04` | Host unreachable | Sem backend disponível e falhas genéricas de conexão |
| `0x07` | Command not supported | Comando diferente de CONNECT |
| `0x08` | Address type not supported | ATYP não suportado |

Quando o backend Tor devolve uma resposta SOCKS não nula, o Dispatcher encaminha essa resposta ao cliente.

## 10. Limitações de protocolo

- Sem BIND.
- Sem UDP ASSOCIATE.
- Sem suporte SOCKS4 ou SOCKS4a.
- Sem autenticação de cliente no listener local.
- Sem proxy HTTP explícito.
- Sem inspeção ou reescrita de HTTP.
- Sem controle de requisições individuais dentro do túnel.
- Sem timeout de inatividade do túnel.
- Sem retry automático para outro backend depois que um backend foi selecionado.
