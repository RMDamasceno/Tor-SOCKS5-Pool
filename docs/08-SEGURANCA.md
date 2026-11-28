# 08. Segurança

## 1. Modelo de confiança

Os componentes confiam na rede Docker `tor-net` e no host que executa Docker Desktop.

```mermaid
flowchart LR
    subgraph TRUSTED_HOST["Host local"]
      APP["Aplicações locais"]
      PORTS["Loopback 127.0.0.1"]
    end
    subgraph DOCKER_NET["Rede Docker tor-net"]
      D["Dispatcher"]
      T["Containers Tor"]
      CTRL["ControlPorts 9051"]
      SOCKS["SOCKSPorts 9050"]
    end
    APP --> PORTS --> D
    D --> SOCKS
    D --> CTRL
    T --> TOR["Rede Tor"]
```

O host e os administradores do Docker são componentes confiáveis. Um processo com privilégios administrativos no host consegue inspecionar containers, variáveis de ambiente, volumes e tráfego local.

## 2. Portas publicadas

O Compose publica:

```yaml
ports:
  - "127.0.0.1:9050:9050"
  - "127.0.0.1:9080:8080"
```

Isso vincula as portas do host ao loopback.

Os Tor nodes não têm `ports:`. Eles usam `expose:` e comunicação pela bridge Docker.

Não altere o mapeamento para `0.0.0.0:9050:9050` ou `0.0.0.0:9080:8080` sem adicionar autenticação, firewall e controles de acesso.

## 3. Autenticação SOCKS

O listener cliente do Dispatcher aceita SOCKS5 sem autenticação.

Consequência: qualquer processo local que consiga acessar `127.0.0.1:9050` consegue solicitar túneis.

O projeto não implementa:

- lista de usuários;
- senha para clientes;
- ACL por processo;
- ACL por destino;
- limitação por identidade cliente.

O mapeamento de loopback é o controle de exposição atual.

## 4. ControlPort

Cada Tor ControlPort escuta em `0.0.0.0:9051` dentro do container e exige `HashedControlPassword`.

O Compose não publica essa porta no host. O Dispatcher acessa os ControlPorts pela rede Docker.

O mesmo segredo é injetado nos oito Tor nodes e no Dispatcher. Um comprometimento de container com acesso à variável de ambiente expõe o segredo e permite controlar os Tor nodes na rede compartilhada.

Não compartilhe `.env`, logs de ambiente, dumps de configuração ou saídas de `docker inspect` sem revisão.

## 5. Segredos

- `.env` contém a senha em texto.
- `.env.example` contém somente um valor ilustrativo.
- `.gitignore` ignora `.env`.
- `setup.ps1` gera uma senha aleatória se não existir arquivo.
- O Tor recebe a senha em variável de ambiente e gera o hash para o `torrc`.
- O Dispatcher usa a senha original para autenticar no ControlPort.

A variável de ambiente não é um cofre. Usuários com acesso ao Docker daemon ou ao processo podem inspecioná-la.

## 6. Hardening existente

O Compose configura:

- `restart: unless-stopped`;
- `init: true`;
- `no-new-privileges:true`;
- `cap_drop: ALL`;
- volumes Tor separados;
- portas de host vinculadas a loopback.

O container Dispatcher usa usuário não-root `app` com UID 10001. O container Tor usa o usuário `debian-tor`.

Essas medidas reduzem privilégios, mas não substituem atualização de imagens, segmentação de rede ou controle de acesso.

## 7. Rede e egress

A bridge Docker precisa permitir que os Tor nodes alcancem a rede Tor. Por isso, a rede não está marcada como `internal: true`.

O código de encaminhamento SOCKS não possui fallback para uma conexão direta. Quando não há backend elegível, ele responde erro.

Isso não equivale a uma política de firewall que impeça qualquer egress direto do container Dispatcher. Um processo comprometido dentro do container ainda teria a conectividade de rede concedida pelo Docker.

## 8. DNS

O Dispatcher encaminha nomes de domínio recebidos em solicitações SOCKS5 para o Tor. Isso não força todas as aplicações do host a enviar DNS pelo proxy.

Quando a aplicação resolve o hostname localmente antes de abrir o túnel, a consulta ocorre fora do Tor. Configure cada aplicação para resolução remota via SOCKS e valide seu comportamento.

## 9. TLS e conteúdo

O Dispatcher encaminha bytes TCP. Não termina TLS e não inspeciona o conteúdo HTTPS.

O exit relay Tor vê o destino da conexão. Conteúdo HTTPS continua protegido pelo TLS entre cliente e servidor, desde que a validação do certificado seja mantida. Tráfego HTTP sem TLS não tem essa proteção.

Não desabilite validação TLS para contornar erros de certificados.

## 10. Logs e dados

- O Tor usa `SafeLogging 1` e envia logs `notice` para stdout.
- O Dispatcher não registra cada URL ou payload.
- Erros inesperados podem gerar stack traces.
- O estado Tor fica em volumes Docker separados.
- Contadores do Dispatcher ficam em memória.
- Não há trilha de auditoria persistente de sessões ou identidades SOCKS.

## 11. Lacunas de segurança conhecidas

- Sem autenticação no SOCKS local.
- Sem autenticação na API.
- Sem TLS na API.
- Sem ACL por destino.
- Sem limitação de taxa por cliente.
- Sem política de egress que impeça conexões diretas de processos comprometidos.
- ControlPorts acessíveis na rede Docker compartilhada mediante senha.
- Segredo compartilhado entre os containers.
- Imagens base sem digest fixo.
- Sem limites de CPU e memória definidos no Compose.
- Sem política de rotação e retenção de logs configurada no projeto.
- Pacote Tor instalado pelo repositório Debian sem versão explicitamente fixada.
- Sem pipeline de análise de vulnerabilidade ou auditoria formal no repositório.

## 12. Recomendações antes de exposição remota

Antes de publicar qualquer listener fora do loopback:

1. Adicione autenticação forte ao SOCKS e à API.
2. Adicione TLS à API.
3. Restrinja clientes por ACL e firewall.
4. Separe a rede de controle da rede de dados.
5. Evite compartilhar a senha de controle entre todos os containers, se a arquitetura evoluir para segredos individuais.
6. Defina política de egress explícita.
7. Fixe imagens por digest e atualize dependências de forma controlada.
8. Implemente auditoria e monitoramento.
9. Faça revisão de segurança independente.

A configuração atual foi desenhada para uso local no host, não como serviço público multiusuário.
