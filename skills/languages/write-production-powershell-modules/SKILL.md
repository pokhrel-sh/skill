---
name: write-production-powershell-modules
description: Build PowerShell modules other teams can rely on, with an explicit manifest, terminating errors, WhatIf support, pipeline input, Pester tests and gallery publishing. Use when a module works in the console but not in automation, ErrorActionPreference Stop is ignored inside module functions, native command failures go unnoticed, or ConvertTo-Json truncates output.
license: MIT
metadata:
  subcategory: scripting
  technologies: powershell, pester, psscriptanalyzer
  stage: implement
  level: mid
  environment: any
  tools: pwsh, pester, psscriptanalyzer, psresourceget
  outputs: module with manifest, Pester tests, analyzer configuration, published package
  related: write-robust-bash-scripts, distribute-cli-binaries, publish-packages-to-npm-and-pypi, design-testable-architecture
  version: '1.0'
  provenance: original
---

# Write production PowerShell modules

End state: `Install-PSResource YourModule` gives a versioned module whose commands fail loudly, honour `-WhatIf`, and behave the same in a console, a scheduled task and CI.

## Discover

- Supported hosts. Windows PowerShell 5.1 and PowerShell 7 differ in encoding (5.1 reads a script without a BOM as ANSI, and `Out-File` writes UTF-16), and in syntax (`??`, ternaries and `-Parallel` exist only in 7).
- How functions are called today: dot-sourced scripts share the caller's scope, modules do not. Code that read a caller's variables stops working.

## Workflow

1. **Lay out one function per file** in `Public/` and `Private/`, with a `.psm1` that dot-sources them. For release, merge them into one `.psm1`; loading many small files is slow on machines with antivirus scanning.
2. **List exports explicitly in the manifest.**

   ```powershell
   @{
       RootModule           = 'Contoso.Ops.psm1'
       ModuleVersion        = '1.4.0'
       GUID                 = '6f0e6a4e-8a5e-4a55-9b7c-0d7a3a2f9c11'
       CompatiblePSEditions = @('Desktop', 'Core')
       PowerShellVersion    = '5.1'
       FunctionsToExport    = @('Get-OpsHost', 'Restart-OpsHost')
       CmdletsToExport      = @()
       VariablesToExport    = @()
       AliasesToExport      = @()
   }
   ```

   Wildcards force PowerShell to load the module just to discover its commands, which slows tab completion and autoloading for everyone.
3. **Set error behaviour inside the module.** A module function does not see `$ErrorActionPreference = 'Stop'` set in the calling *script*; it inherits only the global value. Put `$ErrorActionPreference = 'Stop'` and `Set-StrictMode -Version 3.0` at the top of the `.psm1`. The common parameter `-ErrorAction` does pass through to advanced functions.
4. **Raise errors the caller can handle.** Use `$PSCmdlet.ThrowTerminatingError()` with an error ID when nothing can continue, and `Write-Error` for one bad item among many.
5. **Check native commands.** `git` or `az` returning 1 does not throw. In PowerShell 7.4 and later set `$PSNativeCommandUseErrorActionPreference = $true` in the module (it is `$false` by default). On 5.1 test `$LASTEXITCODE` after each call.
6. **Support pipelines and dry runs.** Pipeline parameters need a `process` block. Without one the function handles only the last item. State-changing functions declare `[CmdletBinding(SupportsShouldProcess)]` and wrap the change in `if ($PSCmdlet.ShouldProcess($target))`.
7. **Analyse, test, publish.** Run `Invoke-ScriptAnalyzer -Path . -Recurse -Settings ./analyzer.psd1` with `PSUseCompatibleSyntax` configured for each target version, then Pester, then `Publish-PSResource -Path ./out/Contoso.Ops`.

## Pitfalls

- **Everything unassigned is output.** `$list.Add($x)` on an `ArrayList` emits an index into your results. Assign it to `$null`.
- **Collections unroll.** Returning an empty array gives the caller `$null`, and a single element loses its array. Callers should wrap calls in `@( )`; return `,$array` only when a consumer truly requires an array.
- **`ConvertTo-Json` stops at depth 2**, turning deeper objects into type names with only a warning. Always pass `-Depth`.
- **`$WhatIfPreference` does not cross** from a calling script into another module, for the same scope reason as errors. Pass `-WhatIf:$WhatIfPreference` explicitly to nested commands.
- **`Write-Host` for data** cannot be captured or tested. Emit objects, and use `Write-Verbose` or `Write-Information` for messages.
- **Mocks that never apply.** Code in the module resolves commands in module scope, so tests need `Mock Get-Thing -ModuleName Contoso.Ops`.
- **Pester versions.** Pester 6 supports 5.1 and 7.4 or later, and adds a `Should-Be` command family next to `Should -Be`. Pin the version in CI.

## Verify

- In a new session with `pwsh -NoProfile`, import by name and compare `Get-Command -Module Contoso.Ops` with the manifest.
- Call a function from a script that sets nothing, with a failing dependency, and confirm that `pwsh -File job.ps1` exits non-zero.
- `Restart-OpsHost -WhatIf` changes nothing, checked against the real system or a mock with `Should -Invoke -Times 0`.
- Run the Pester suite on both Windows PowerShell 5.1 and PowerShell 7 if the manifest claims both.

## References

- [about_Module_Manifests](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_module_manifests)
- [about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables)
- [Everything about ShouldProcess](https://learn.microsoft.com/en-us/powershell/scripting/learn/deep-dives/everything-about-shouldprocess)
- [Pester: mocking in modules](https://pester.dev/docs/usage/modules)
