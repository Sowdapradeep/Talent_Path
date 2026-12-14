# Optional, Windows with Microsoft Word: fills in the table of contents and page numbers,
# then writes the final .docx and a .pdf next to ARCHITECTURE.md.
#   powershell -ExecutionPolicy Bypass -File docs/architecture/export/finalize_with_word.ps1
$ErrorActionPreference = "Stop"
$dir  = Resolve-Path (Join-Path $PSScriptRoot "..")
$docx = Join-Path $dir "TalentPath_Architecture_Document.docx"
$pdf  = Join-Path $dir "TalentPath_Architecture_Document.pdf"
$tmp  = Join-Path $env:TEMP ("talentpath-ad-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $tmp | Out-Null
# Work on a local copy: Word can stall when the source sits on a mapped, virtual or nearly full drive.
$src = Join-Path $tmp "in.docx"
Copy-Item $docx $src
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open([string]$src, $false, $true)
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Fields.Update() | Out-Null
    # Word cannot always save directly onto mapped/virtual drives, so save locally and copy.
    $doc.SaveAs2((Join-Path $tmp "out.pdf"), 17)   # PDF first: saving the .docx first can leave Word waiting on a hidden dialog
    $doc.SaveAs2((Join-Path $tmp "out.docx"), 16)
    $pages = $doc.ComputeStatistics(2)
    $doc.Close($false)
} finally {
    $word.Quit()
}
Copy-Item (Join-Path $tmp "out.docx") $docx -Force
Copy-Item (Join-Path $tmp "out.pdf") $pdf -Force
Remove-Item $tmp -Recurse -Force
Write-Output "finalized $docx and $pdf ($pages pages)"
