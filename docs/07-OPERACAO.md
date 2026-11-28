# 07. Operação

## 1. Pré-requisitos

- Windows 11.
- Docker Desktop em execução.
- Containers Linux habilitados.
- Docker Compose v2.
- PowerShell 5.1 ou 7.
- Acesso de saída à Internet.

Os scripts PowerShell usam `D:\Works\tor-proxy` como caminho fixo. Se o projeto estiver em outro diretório, ajuste o caminho nos scripts antes de executá-los.

## 2. Preparar

```powershell
Set-Location D:\Works\tor-proxy
.\setup.ps1
```

O script:

1. Cria o diretório de referência, se necessário.
2. Verifica se o Docker CLI existe.
3. Confirma que o Docker Engine responde.
4. Cria `.env` com uma senha aleatória se o arquivo não existir.
5. Executa `docker compose config` para validar a configuração.

O script não inicia os containers.

## 3. Construir e iniciar

```powershell
.\start.ps1
```

O script executa:

```powershell
docker compose build
docker compose up -d
docker compose ps
```

A inicialização do Tor não termina quando os containers ficam `Started`. Aguarde bootstrap.

## 4. Aguardar prontidão

Para aguardar ao menos um backend pronto:

```powershell
$deadline = (Get-Date).AddMinutes(5)

do {
    try {
        $s = Invoke-RestMethod http://127.0.0.1:9080/status -TimeoutSec 5
        $ready = @($s.backends | Where-Object {
            $_.healthy -and $_.bootstrapped
        }).Count

        Write-Host "Backends prontos: $ready/$($s.backends.Count)"

        if ($ready -gt 0) {
            break
        }
    }
    catch {
        Write-Host "API ainda não está pronta."
    }

    Start-Sleep -Seconds 5
} while ((Get-Date) -lt $deadline)
```

Para exigir os oito backends:

```powershell
if ($ready -ne 8) {
    throw "Pool parcial: $ready/8 backends prontos."
}
```

O número 8 é o valor fixo da configuração atual.

## 5. Consultar estado

```powershell
.\status.ps1
```

Ou:

```powershell
$s = Invoke-RestMethod http://127.0.0.1:9080/status
$s.backends | Format-Table name, healthy, bootstrapped, active_connections, max_connections, last_error
```

`ready=true` significa que ao menos um backend está pronto. Para conferir a capacidade integral, conte os backends que tenham `healthy=true` e `bootstrapped=true`.

## 6. Validar saída Tor

```powershell
.\verify.ps1
```

O script:

1. Consulta `/readyz`.
2. Executa `curl.exe` por `--socks5-hostname 127.0.0.1:9050`.
3. Consulta `https://check.torproject.org/api/ip`.
4. Verifica `IsTor`.
5. Exibe o IP de saída observado.

Esse teste valida uma conexão de saída. Não valida a distribuição por todos os oito backends.

## 7. Logs

```powershell
docker compose logs -f dispatcher
docker compose logs -f tor01
docker compose logs --tail 150 tor02
docker compose ps
```

O Dispatcher registra o resumo do pool a cada 30 segundos. Erros comuns de sessão são registrados em nível DEBUG e não aparecem no nível INFO padrão. Exceções inesperadas são registradas com stack trace.

## 8. Parar

```powershell
.\stop.ps1
```

O script executa `docker compose down`.

Isso remove os containers e a rede Compose, mas preserva os volumes nomeados dos oito clientes Tor.

## 9. Apagar o estado persistente Tor

```powershell
docker compose down -v
```

Esse comando remove os volumes nomeados. O estado de cliente e os dados de guard de cada instância serão perdidos. Na próxima inicialização, cada Tor criará novo estado local.

Não execute esse comando como procedimento de limpeza rotineiro.

## 10. Atualizar configuração

Depois de editar `config/settings.yaml`:

```powershell
docker compose build dispatcher
docker compose up -d --no-deps --force-recreate dispatcher
```

Depois de editar `tor/entrypoint.sh` ou `tor/Dockerfile`:

```powershell
docker compose build
docker compose up -d --force-recreate
```

Mudanças no arquivo `.env` exigem recriação dos serviços para que os novos valores sejam injetados.

## 11. Integração com FreeLLMAPI

Configure:

```text
Enabled: ON
Mode: forward
Proxy URL: socks5h://127.0.0.1:9050
```

Faça um teste de conectividade no FreeLLMAPI e confira `/status` em paralelo. A API de estado mostra qual backend recebeu sessões ativas, mas não identifica o provedor ou a requisição HTTP de origem.

## 12. Rotina operacional sugerida

Antes de uma janela de uso:

1. Confirme Docker Desktop ativo.
2. Consulte `docker compose ps`.
3. Confirme o número de backends prontos em `/status`.
4. Execute `verify.ps1`.
5. Confira os logs do Dispatcher.
6. Monitore `active_connections` durante o uso.
7. Ao encerrar, confirme que as reservas retornaram a zero.

## 13. Limitações de shutdown

O código fecha listeners e conexões de controle ao receber SIGINT ou SIGTERM. Ele não implementa uma rotina de drain completo das sessões SOCKS ativas. Uma parada do stack interrompe túneis em andamento.

Planeje atualizações e reinicializações para períodos sem sessões importantes.
