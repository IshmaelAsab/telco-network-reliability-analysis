# Opens each generated .docx in Microsoft Word, updates every field (Table of Contents,
# List of Figures, SEQ captions, page numbers), saves it, and exports a PDF next to it.
# Usage (from the project root):
#   powershell -NoProfile -ExecutionPolicy Bypass -File _doc/_build/finalise_docs.ps1
param(
    [string[]]$Files = @("_doc\Network_Reliability_Solution_Documentation.docx", "_doc\Network_Reliability_Solution_Plan.docx")
)
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    foreach ($f in $Files) {
        $path = Join-Path $root $f
        $doc = $word.Documents.Open($path, $false, $false)
        # Two passes: page numbers settle after the TOC and figure list take their final length
        for ($i = 0; $i -lt 2; $i++) {
            $doc.Fields.Update() | Out-Null
            foreach ($toc in $doc.TablesOfContents) { $toc.Update() | Out-Null }
            foreach ($tof in $doc.TablesOfFigures) { $tof.Update() | Out-Null }
            $doc.Repaginate()
        }
        $doc.Save()
        $pdf = [System.IO.Path]::ChangeExtension($path, ".pdf")
        $doc.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 0, 0, 7, $true, $true, 1)  # 17 = PDF; bookmarks from headings
        $pages = $doc.ComputeStatistics(2)
        $figs = $doc.TablesOfFigures.Count
        $tocs = $doc.TablesOfContents.Count
        $doc.Close($false)
        Write-Output ("{0}: {1} pages, {2} TOC, {3} figure list -> {4}" -f (Split-Path $path -Leaf), $pages, $tocs, $figs, (Split-Path $pdf -Leaf))
    }
}
finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
