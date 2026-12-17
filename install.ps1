# Aula Privat Assistent - installation med én linje (Windows)
#
# Åbn PowerShell, og indsæt:
#   irm https://raw.githubusercontent.com/vintermsi/aula-privat-assistent/main/install.ps1 | iex
#
# Scriptet:
#   1. installerer programmet "uv" fra astral.sh, hvis du ikke har det
#      (uv henter Python og de rigtige pakker)
#   2. henter Aula Privat Assistent fra GitHub til en midlertidig mappe
#   3. starter installationen, som åbner en guide i din browser
#   4. sletter den midlertidige mappe igen

& {
    $ErrorActionPreference = 'Stop'
    $repo = if ($env:AULA_PRIVAT_REPO) { $env:AULA_PRIVAT_REPO } else { 'vintermsi/aula-privat-assistent' }
    $branch = if ($env:AULA_PRIVAT_BRANCH) { $env:AULA_PRIVAT_BRANCH } else { 'main' }
    $archive = if ($env:AULA_PRIVAT_ARCHIVE) { $env:AULA_PRIVAT_ARCHIVE } else { "https://github.com/$repo/archive/refs/heads/$branch.zip" }

    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    } catch {}
    $oldEncoding = [Console]::OutputEncoding
    try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

    function Find-Uv {
        $cmd = Get-Command uv -ErrorAction SilentlyContinue
        if ($cmd) { return $cmd.Source }
        $local = Join-Path $env:USERPROFILE '.local\bin\uv.exe'
        if (Test-Path $local) { return $local }
        $cargo = Join-Path $env:USERPROFILE '.cargo\bin\uv.exe'
        if (Test-Path $cargo) { return $cargo }
        return $null
    }

    Write-Host ''
    Write-Host '  Aula Privat Assistent' -ForegroundColor Cyan
    Write-Host '  Gør klar til installationen ...'
    Write-Host ''

    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('aula-privat-' + [guid]::NewGuid().ToString('N'))
    try {
        $uv = Find-Uv
        if (-not $uv) {
            Write-Host '  Installerer hjælpeprogrammet uv (fra astral.sh) ...'
            powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" | Out-Host
            $uv = Find-Uv
            if (-not $uv) {
                Write-Host ''
                Write-Host '  Det lykkedes ikke at installere uv.' -ForegroundColor Red
                Write-Host '  Prøv at lukke PowerShell, åbne det igen og indsætte linjen igen.'
                return
            }
            Write-Host '  [OK] uv er installeret'
        }

        # En meget gammel uv kan ikke læse pakkelisten. Prøv at opdatere den.
        $ErrorActionPreference = 'Continue'
        $ver = "$(& $uv --version)"
        if ($ver -match 'uv 0\.([0-8])\.') {
            Write-Host '  Opdaterer uv ...'
            & $uv self update *> $null
            $ver = "$(& $uv --version)"
            if ($ver -match 'uv 0\.([0-8])\.') {
                Write-Host '  Din version af uv er for gammel. Skriv dette, og prøv så igen:' -ForegroundColor Red
                Write-Host '    uv self update'
                return
            }
        }
        $ErrorActionPreference = 'Stop'

        Write-Host '  Henter Aula Privat Assistent ...'
        New-Item -ItemType Directory -Path $tmp | Out-Null
        $zip = Join-Path $tmp 'aula-privat.zip'
        $oldProgress = $ProgressPreference
        $ProgressPreference = 'SilentlyContinue'
        try {
            if ($archive -notmatch '^https?://' -and (Test-Path -LiteralPath $archive)) {
                Copy-Item -LiteralPath $archive -Destination $zip
            } else {
                Invoke-WebRequest -UseBasicParsing -Uri $archive -OutFile $zip
            }
            Expand-Archive -LiteralPath $zip -DestinationPath $tmp -Force
        } finally {
            $ProgressPreference = $oldProgress
        }
        $src = Get-ChildItem -LiteralPath $tmp -Directory | Select-Object -First 1
        if (-not $src) { throw 'Den hentede fil var tom.' }
        Write-Host '  [OK] Hentet'
        Write-Host '  Starter installationen. Første gang kan der gå et minut, før der sker noget ...'

        $extra = @()
        if ($env:AULA_PRIVAT_INSTALL_ARGS) { $extra = $env:AULA_PRIVAT_INSTALL_ARGS -split ' ' }
        $ErrorActionPreference = 'Continue'
        & $uv run --quiet --directory $src.FullName --frozen --no-dev aula-privat install --source $src.FullName @extra
    } catch {
        Write-Host ''
        Write-Host "  Noget gik galt: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host '  Tjek din internetforbindelse, og prøv igen.'
    } finally {
        Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
        try { [Console]::OutputEncoding = $oldEncoding } catch {}
    }
}
