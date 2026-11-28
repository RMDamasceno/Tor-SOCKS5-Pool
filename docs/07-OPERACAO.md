# 07. Operação

## 1. Requisitos

O stack é executado em containers Linux e pode ser operado a partir de Windows, Linux ou macOS.

| Plataforma | Requisitos locais |
|---|---|
| Windows | Docker Desktop com containers Linux, Docker Compose, PowerShell 5.1 ou 7 e curl.exe |
| Linux | Docker Engine, Docker Compose plugin, Bash, curl e Python 3.9+ |
| macOS | Docker Desktop, Docker Compose, Bash, curl e Python 3.9+ |

O Docker Engine precisa estar em execução. No Linux, o usuário precisa de permissão para acessar o daemon. No macOS, Docker Desktop deve estar em estado Running.

Os scripts Windows usam o diretório de sua própria localização. Os scripts Bash usam a raiz do repositório calculada a partir do caminho do script.

## 2. Validar dependências

Windows:

~~~powershell
.\check-deps.ps1
~~~

Linux e macOS:

~~~bash
bash scripts/unix/check-deps.sh
~~~

Os validadores verificam Docker CLI, Docker Engine, Docker Compose e clientes HTTP necessários. O validador Unix também exige Python 3.9 ou superior para geração do segredo e interpretação de JSON.

Os scripts não instalam dependências nem alteram configurações privilegiadas do sistema.

## 3. Preparar

Windows:

~~~powershell
.\setup.ps1
~~~

Linux e macOS:

~~~bash
bash scripts/unix/setup.sh
~~~

O setup:

1. valida as dependências locais;
2. cria .env com uma senha aleatória se o arquivo não existir;
3. preserva um .env existente;
4. valida a configuração com docker compose config.

A senha contém 48 bytes aleatórios codificados em hexadecimal. O arquivo não é um cofre de segredos. Proteja seu acesso.

## 4. Construir e iniciar

Windows:

~~~powershell
.\start.ps1
~~~

Linux e macOS:

~~~bash
bash scripts/unix/start.sh
~~~

Os scripts constroem as imagens, iniciam os serviços e aguardam a prontidão do Dispatcher por até cinco minutos.

A inicialização do Tor não termina quando os containers ficam Started. Aguarde bootstrap. A prontidão indica que pelo menos um backend está saudável e inicializado, não que todos os oito estejam prontos.

## 5. Aguardar e conferir todos os backends

Consulte a API:

~~~bash
curl http://127.0.0.1:9080/status
~~~

Para exigir os oito backends, confira os campos healthy e bootstrapped em cada item de backends. O valor ready=true significa que ao menos um backend está pronto.

## 6. Estado

Windows:

~~~powershell
.\status.ps1
~~~

Linux e macOS:

~~~bash
bash scripts/unix/status.sh
~~~

A consulta inclui o estado dos containers e o status publicado pelo Dispatcher.

## 7. Validar saída Tor

Windows:

~~~powershell
.\verify.ps1
~~~

Linux e macOS:

~~~bash
bash scripts/unix/verify.sh
~~~

O script consulta /readyz e realiza uma requisição HTTPS através de socks5h://127.0.0.1:9050 para check.torproject.org. Ele valida o campo IsTor da resposta.

Esse teste valida uma conexão de saída. Não valida a distribuição por todos os oito backends nem a diversidade dos IPs de saída.

## 8. Logs

Windows:

~~~powershell
.\logs.ps1
.\logs.ps1 dispatcher --tail 150
~~~

Linux e macOS:

~~~bash
bash scripts/unix/logs.sh
bash scripts/unix/logs.sh dispatcher --tail 150
~~~

Também é possível chamar docker compose logs diretamente.

## 9. Testes unitários

Windows:

~~~powershell
.\test.ps1
~~~

Linux e macOS:

~~~bash
bash scripts/unix/test.sh
~~~

Comando Docker equivalente:

~~~bash
docker compose run --rm --no-deps dispatcher python -m unittest discover -s /app/tests -v
~~~

Os testes unitários não exigem os oito processos Tor em execução. Os testes de integração da raiz exigem o stack ativo.

## 10. Parar

Windows:

~~~powershell
.\stop.ps1
~~~

Linux e macOS:

~~~bash
bash scripts/unix/stop.sh
~~~

O comando padrão remove containers e a rede Compose, mas preserva os volumes nomeados dos oito clientes Tor.

## 11. Remover os dados persistentes

Windows, com confirmação:

~~~powershell
.\stop.ps1 -RemoveVolumes
~~~

Linux e macOS, com confirmação:

~~~bash
bash scripts/unix/stop.sh --volumes
~~~

Esse comando remove os volumes nomeados e apaga o estado persistente dos clientes Tor. A próxima inicialização cria novo estado local.

Não execute essa operação como procedimento de parada rotineira.

## 12. Integração com aplicações cliente

A solução é independente de aplicação. Configure qualquer cliente que ofereça suporte a proxy SOCKS5 TCP com:

~~~text
socks5h://127.0.0.1:9050
~~~

Exemplo de verificação com curl:

~~~bash
curl --proxy socks5h://127.0.0.1:9050 https://check.torproject.org/api/ip
~~~

O sufixo h solicita resolução remota do hostname pelo proxy. O comportamento de variáveis de ambiente como ALL_PROXY depende da aplicação cliente. Prefira configurar o proxy diretamente no cliente quando houver essa opção.

O Dispatcher não conhece a identidade da aplicação, o provedor, a URL de negócio ou a semântica da requisição HTTP. Ele recebe conexões SOCKS5 e encaminha túneis TCP.

## 13. Atualizar configuração

Depois de editar config/settings.yaml:

~~~bash
docker compose build dispatcher
docker compose up -d --no-deps --force-recreate dispatcher
~~~

Depois de editar tor/entrypoint.sh ou tor/Dockerfile:

~~~bash
docker compose build
docker compose up -d --force-recreate
~~~

Mudanças em .env exigem recriação dos serviços para que os novos valores sejam injetados. Atualize os oito clientes Tor e o Dispatcher de forma coordenada.

## 14. Rotina operacional

Antes de uma janela de uso:

1. Confirme Docker Desktop ou Docker Engine ativo.
2. Consulte docker compose ps.
3. Confirme o número de backends prontos em /status.
4. Execute o script verify da plataforma.
5. Confira os logs do Dispatcher.
6. Monitore active_connections durante o uso.
7. Ao encerrar, confirme que as reservas retornaram a zero.

## 15. Limitações de shutdown

O código fecha listeners e conexões de controle ao receber SIGINT ou SIGTERM. Ele não implementa drain completo de sessões SOCKS ativas. Uma parada do stack interrompe túneis em andamento.

Planeje atualizações e reinicializações para períodos sem sessões importantes.
