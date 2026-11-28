# 13. Plataformas Linux e macOS

Este guia descreve os requisitos e a operação do Tor SOCKS5 Pool em Linux e macOS. Os scripts Bash ficam em scripts/unix e são compartilhados pelas duas plataformas.

A aplicação não instala Docker, altera grupos do sistema, modifica o firewall nem solicita privilégios administrativos automaticamente. Essas tarefas dependem da distribuição Linux ou da política de administração do macOS.

## 1. Matriz de compatibilidade

| Item | Linux | macOS |
|---|---|---|
| Container runtime | Docker Engine | Docker Desktop |
| Orquestração | Docker Compose plugin v2 ou superior | Docker Compose incluído no Docker Desktop |
| Shell | Bash | Bash |
| HTTP client | curl | curl |
| Python local | 3.9 ou superior | 3.9 ou superior |
| Runtime Python do Dispatcher | Dentro da imagem Docker | Dentro da imagem Docker |
| Tor | Dentro de containers Linux | Dentro de containers Linux via Docker Desktop |

O Python local é usado pelos scripts para gerar segredos, interpretar respostas JSON e executar verificações. A aplicação Dispatcher executa no container Python 3.12.

## 2. Preparação no Linux

Instale e configure:

1. Docker Engine compatível com sua distribuição.
2. Plugin Docker Compose v2 ou superior.
3. Bash.
4. curl.
5. Python 3.9 ou superior.

Referências oficiais:

- Docker Engine: https://docs.docker.com/engine/install/
- Docker Compose plugin: https://docs.docker.com/compose/install/linux/
- Pós-instalação Linux: https://docs.docker.com/engine/install/linux-postinstall/

Confirme que o usuário atual consegue acessar o Docker daemon:

~~~bash
docker version
docker compose version
docker info
~~~

Se docker info retornar erro de permissão, verifique o socket Docker e a associação ao grupo docker. Em instalações que adotam esse grupo, o administrador pode executar:

~~~bash
sudo usermod -aG docker "$USER"
~~~

Encerre a sessão e entre novamente para atualizar os grupos. O grupo docker concede privilégios equivalentes a root em muitos ambientes. Não o conceda a usuários não confiáveis.

Em servidores com systemd, o daemon costuma ser iniciado com:

~~~bash
sudo systemctl enable --now docker
~~~

O nome do serviço e o gerenciador de serviços variam entre distribuições.

## 3. Preparação no macOS

Instale Docker Desktop para macOS, usando o pacote compatível com a arquitetura do computador, Apple silicon ou Intel:

https://docs.docker.com/desktop/setup/install/mac-install/

Depois:

1. Abra Docker Desktop.
2. Aguarde o estado Running.
3. Abra um Terminal.
4. Confirme Docker CLI, Compose, curl e Python.

~~~bash
docker version
docker compose version
docker info
curl --version
python3 --version
~~~

O Docker Desktop executa containers Linux em uma VM gerenciada. Os caminhos de volumes nomeados permanecem sob gestão do Docker Desktop; não são diretórios de dados Tor diretamente no filesystem do macOS.

## 4. Validar dependências

Na raiz do repositório:

~~~bash
bash scripts/unix/check-deps.sh
~~~

O validador confere:

- sistema operacional Linux ou macOS;
- presença do Docker CLI;
- presença do plugin Docker Compose;
- disponibilidade do Docker Engine;
- presença do curl;
- presença do Python 3.9 ou superior.

O script não instala dependências. Se algum item estiver ausente, instale-o pelo método oficial da sua plataforma e execute a validação novamente.

## 5. Preparar configuração

~~~bash
bash scripts/unix/setup.sh
~~~

O script cria .env somente quando ele ainda não existe. A senha TOR_CONTROL_PASSWORD recebe 48 bytes criptograficamente aleatórios, codificados em hexadecimal. O arquivo recebe permissão 0600 em sistemas Unix.

O script preserva um .env existente. Se precisar substituir a senha, pare e recrie os oito Tor nodes e o Dispatcher de forma coordenada. Não altere o segredo enquanto os serviços estão em execução.

Valide manualmente:

~~~bash
test -f .env && ls -l .env
docker compose config --quiet
~~~

Não publique o arquivo .env nem copie seu conteúdo para logs ou tickets.

## 6. Construir e iniciar

~~~bash
bash scripts/unix/start.sh
~~~

O script:

1. valida dependências;
2. prepara .env se necessário;
3. valida a configuração Compose;
4. constrói as imagens;
5. inicia o stack;
6. aguarda a prontidão da API por até cinco minutos;
7. exibe os containers.

O primeiro bootstrap depende da conectividade com a rede Tor. A prontidão do Dispatcher exige ao menos um backend elegível. Para exigir os oito backends, consulte /status e confirme individualmente os campos healthy e bootstrapped.

## 7. Estado, logs e verificação

~~~bash
bash scripts/unix/status.sh
bash scripts/unix/logs.sh
bash scripts/unix/verify.sh
~~~

Para acompanhar somente o Dispatcher:

~~~bash
bash scripts/unix/logs.sh dispatcher
~~~

Para acompanhar um cliente Tor:

~~~bash
bash scripts/unix/logs.sh tor01
~~~

O teste verify realiza uma conexão HTTPS pelo proxy e consulta o endpoint público de verificação do Tor. Ele confirma somente a rota daquela conexão. Não comprova que todos os backends foram utilizados.

## 8. Testes unitários

~~~bash
bash scripts/unix/test.sh
~~~

O script constrói a imagem Dispatcher e executa os testes unitários dentro do container, sem iniciar dependências do Compose.

Os testes de integração da raiz exigem o stack ativo. Consulte docs/09-TESTES-E-VALIDACAO.md.

## 9. Parar e remover dados

Parar preservando volumes:

~~~bash
bash scripts/unix/stop.sh
~~~

Parar e remover os volumes após confirmação explícita:

~~~bash
bash scripts/unix/stop.sh --volumes
~~~

A remoção dos volumes apaga o estado persistente dos oito clientes Tor. Não use essa opção como rotina de reinicialização.

## 10. Problemas comuns

### Docker CLI não encontrado

Instale Docker Engine no Linux ou Docker Desktop no macOS. Reabra o terminal e confirme que o executável docker está no PATH.

### Docker Engine não alcançável

No Linux, verifique o serviço Docker e as permissões do socket. No macOS, abra Docker Desktop e aguarde a inicialização da VM.

### Docker Compose não encontrado

Instale o plugin Compose no Linux ou atualize Docker Desktop no macOS. O comando exigido é docker compose, com espaço, e não o binário legado docker-compose.

### Python local ausente ou antigo

Instale Python 3.9 ou superior e confirme que python3 resolve para a versão esperada. O script não modifica o PATH do sistema.

### Portas locais em uso

As portas padrão do host são 9050 para SOCKS5 e 9080 para API. Identifique o processo que ocupa a porta antes de alterar o Compose. Atualize também os scripts de verificação se mudar os valores.

### Permissão negada no .env

O setup cria o arquivo com modo 0600. O usuário que executa os scripts precisa ser o proprietário ou ter permissão de leitura. Não torne o segredo legível globalmente para resolver erros de permissão.

### Bootstrap Tor não termina

Consulte docker compose logs tor01 e verifique DNS, firewall, proxy corporativo, relógio do sistema e conectividade de saída. O projeto não contorna bloqueios de rede automaticamente.

## 11. Diferenças de filesystem

O projeto usa volumes nomeados para persistência Tor. Não depende de bind mounts para os dados dos nós. Isso reduz diferenças de permissões entre ext4, APFS e o filesystem virtual do Docker Desktop.

O arquivo .env permanece no diretório do projeto e deve ser protegido pelo usuário do host. Em Linux e macOS, setup aplica modo 0600. No Windows, a proteção depende das ACLs do diretório e do usuário.

## 12. Escopo de suporte

Os scripts são portáveis entre Linux e macOS, mas não eliminam diferenças de kernel, arquitetura de CPU, Docker Desktop, firewall, DNS ou política corporativa. O suporte real deve ser confirmado no sistema de destino com check-deps, build, verify e testes de integração.
