$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$env:PSModulePath=Join-Path $PSHOME 'Modules'
$inputBytes=[Convert]::FromBase64String('SCOPE64')
$tv=[Text.Encoding]::UTF8.GetString($inputBytes) | ConvertFrom-Json
$ip=$tv.ip
$aliasName=$tv.adapter
$prefix=[int]$tv.prefix
$targetPort=[int]$tv.port
$ruleName=$tv.name
$program=$tv.program
$cidr=$tv.cidr
$masked=$tv.masked
function Confirm-HomeScope {
    $nic=@(Get-NetConnectionProfile | Where-Object { $_.InterfaceAlias -ceq $aliasName -and $_.NetworkCategory -eq 'Private' })
    if ($nic.Count -ne 1) {return 46}
    $addr=@(Get-NetIPAddress -InterfaceIndex $nic[0].InterfaceIndex -AddressFamily IPv4 -AddressState Preferred | Where-Object {
        $_.IPAddress -eq $ip -and $_.PrefixLength -eq $prefix -and -not $_.SkipAsSource
    })
    if ($addr.Count -ne 1) {return 46}
    $policy=@(Get-NetFirewallProfile -Name Private -PolicyStore ActiveStore)
    if ($policy.Count -ne 1) {return 44}
    if ($policy[0].Enabled -eq 'False' -or $policy[0].AllowLocalFirewallRules -eq 'False' -or $policy[0].AllowInboundRules -eq 'False') {return 43}
    if ($policy[0].Enabled -ne 'True' -or [string]$policy[0].AllowLocalFirewallRules -notin @('True','NotConfigured') -or [string]$policy[0].AllowInboundRules -notin @('True','NotConfigured')) {return 44}
    return 40
}
function Read-TvRule([string]$store) {
    try {
        $matchesFound=@(Get-NetFirewallRule -PolicyStore $store -Name $ruleName -ErrorAction Stop)
    } catch {
        if ($_.CategoryInfo.Category -eq 'ObjectNotFound' -and
            $_.InvocationInfo.MyCommand.Name -ceq 'Get-NetFirewallRule' -and
            $_.TargetObject -is [string] -and $_.TargetObject -ceq $ruleName -and
            $_.FullyQualifiedErrorId -cin @('CmdletizationQuery_NotFound_Name,Get-NetFirewallRule','CmdletizationQuery_NotFound_InstanceID,Get-NetFirewallRule')) {return 41}
        return 44
    }
    if ($matchesFound.Count -eq 0) {return 41}
    if ($matchesFound.Count -ne 1) {return 45}
    $r=$matchesFound[0]
    $addresses=@($r | Get-NetFirewallAddressFilter)
    $ports=@($r | Get-NetFirewallPortFilter)
    $apps=@($r | Get-NetFirewallApplicationFilter)
    $interfaces=@($r | Get-NetFirewallInterfaceFilter)
    if ($addresses.Count -ne 1 -or $ports.Count -ne 1 -or $apps.Count -ne 1 -or $interfaces.Count -ne 1) {return 45}
    if ($r.Name -ceq $ruleName -and $r.DisplayName -ceq $tv.display -and $r.Direction -eq 'Inbound' -and $r.Action -eq 'Allow' -and
        $r.Enabled -eq 'True' -and $r.Profile -eq 'Private' -and $r.EdgeTraversalPolicy -eq 'Block' -and
        ($interfaces[0].InterfaceAlias -join ',') -ceq $aliasName -and
        ($addresses[0].LocalAddress -join ',') -eq $ip -and ($addresses[0].RemoteAddress -join ',') -in @($cidr,$masked) -and
        $ports[0].Protocol -in @('TCP',6) -and ($ports[0].LocalPort -join ',') -eq [string]$targetPort -and
        ($ports[0].RemotePort -join ',') -eq 'Any' -and $apps[0].Program -ieq $program) {return 40}
    return 45
}
function Read-LocalTv {
    $policy=New-Object -ComObject HNetCfg.FwPolicy2
    if (($policy.CurrentProfileTypes -band 2) -ne 2 -or !$policy.FirewallEnabled(2) -or $policy.BlockAllInboundTraffic(2) -or $policy.LocalPolicyModifyState -ne 0) {return 43}
    if (@($policy.ExcludedInterfaces(2)) -contains $aliasName) {return 43}
    $r=$policy.Rules.Item($tv.display)
    if (!$r) {return 44}
    if ($r.Name -cne $tv.display -or !$r.Enabled -or $r.Profiles -ne 2 -or $r.Direction -ne 1 -or $r.Action -ne 1 -or $r.EdgeTraversal -or
        $r.Protocol -ne 6 -or $r.LocalPorts -ne [string]$targetPort -or $r.RemotePorts -ne '*' -or
        $r.LocalAddresses -notin @($ip,($ip+'-'+$ip),($ip+'/255.255.255.255')) -or $r.RemoteAddresses -notin @($cidr,$masked) -or
        $r.ApplicationName -ine $program -or @($r.Interfaces).Count -ne 1 -or ($r.Interfaces -join ',') -cne $aliasName) {return 45}
    return 40
}
function Test-TvPair {
    $active=Read-TvRule 'ActiveStore'
    $saved=Read-TvRule 'PersistentStore'
    if ($active -eq 45 -or $saved -eq 45) {return 45}
    if ($active -eq 44 -or $saved -eq 44) {return 44}
    if ($active -ne $saved) {return 45}
    return $active
}
function Test-TvScope {
    $status=Confirm-HomeScope
    if ($status -ne 40) {return $status}
    return (Test-TvPair)
}
try {
    if ($tv.monitor) {exit (Read-LocalTv)}
    if ($tv.remove -and !$tv.pipe) {exit (Test-TvPair)}
    if (!$tv.pipe) {exit (Test-TvScope)}
    Write-Host 'Radio Valley Live - verifying the approved Private Windows rule. This window will close automatically.'
    $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
    $principal=[Security.Principal.WindowsPrincipal]::new($identity)
    if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {exit 42}
    $channel=[IO.Pipes.NamedPipeClientStream]::new('.', $tv.pipe, [IO.Pipes.PipeDirection]::InOut, [IO.Pipes.PipeOptions]::None, [Security.Principal.TokenImpersonationLevel]::Identification)
    $channel.Connect(10000)
    $first=$true
    while ($channel.ReadByte() -eq 63) {
        try {
            if ($tv.remove) {
                $result=Test-TvPair
                if ($result -eq 40) {
                    Remove-NetFirewallRule -PolicyStore PersistentStore -Name $ruleName -ErrorAction Stop
                    $result=Test-TvPair
                }
                if ($result -eq 41) {$result=40}
            } else {$result=Test-TvScope}
            if (!$tv.remove -and $first -and $result -eq 41) {
                $result=Confirm-HomeScope
                if ($result -eq 40) {
                    New-NetFirewallRule -PolicyStore PersistentStore -Name $ruleName -DisplayName $tv.display -Direction Inbound -Action Allow -Enabled True -Protocol TCP -Profile Private -LocalAddress $ip -RemoteAddress $cidr -LocalPort $targetPort -InterfaceAlias $aliasName -Program $program -EdgeTraversalPolicy Block -ErrorAction Stop | Out-Null
                    $result=Test-TvScope
                }
            }
            if ($result -eq 41) {$result=45}
        } catch {
            $result=44
            if ($_.CategoryInfo.Category -eq 'PermissionDenied' -and $_.InvocationInfo.MyCommand.Name -eq 'New-NetFirewallRule') {$result=43}
        }
        $first=$false
        $channel.WriteByte([byte]$result)
        $channel.Flush()
        if ($result -ne 40) {break}
    }
    $channel.Dispose()
    if ($targetPort -ne 8781 -and $result -eq 40) {exit 0}
} catch {exit 44}
exit 44
