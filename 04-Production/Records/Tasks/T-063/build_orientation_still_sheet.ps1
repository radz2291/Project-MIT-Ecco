$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$production = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$shots = Join-Path $production 'Shots'
$section1 = Join-Path $shots 'S01-S02/Previews/ECCO-063_Orientation_v028'
$section4 = Join-Path $shots 'S04/Previews/ECCO-063_Orientation'
$section5 = Join-Path $shots 'S05/Previews'
$s05 = Get-Content -Raw (Join-Path $shots 'S05/Notes/v030-orientation.json') | ConvertFrom-Json

$canvas = [System.Drawing.Bitmap]::new(1992, 1286)
$draw = [System.Drawing.Graphics]::FromImage($canvas)
$draw.SmoothingMode = 'AntiAlias'
$draw.InterpolationMode = 'HighQualityBicubic'
$draw.TextRenderingHint = 'AntiAliasGridFit'
$draw.Clear([System.Drawing.ColorTranslator]::FromHtml('#11171e'))

function Color($hex) { [System.Drawing.ColorTranslator]::FromHtml($hex) }
function Text($value, $x, $y, $size, $hex, [switch]$Bold) {
    $style = if ($Bold) { 'Bold' } else { 'Regular' }
    $font = [System.Drawing.Font]::new('Segoe UI', $size, $style, 'Pixel')
    $brush = [System.Drawing.SolidBrush]::new((Color $hex))
    $draw.DrawString($value, $font, $brush, $x, $y)
    $brush.Dispose()
    $font.Dispose()
}

function Panel($path, $left, $top, $title, $note) {
    $still = [System.Drawing.Image]::FromFile($path)
    $draw.DrawImage($still, [System.Drawing.Rectangle]::new($left, $top, 960, 540))
    $still.Dispose()
    Text $title $left ($top - 30) 23 '#f0f5f9' -Bold
    Text $note ($left + 488) ($top - 26) 17 '#b6c4d0'
}

function Callout($left, $top, $label, $ox, $oy, $tx, $ty, $hex) {
    $pen = [System.Drawing.Pen]::new((Color $hex), 2)
    $dot = [System.Drawing.SolidBrush]::new((Color $hex))
    $fill = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(218, 17, 23, 30))
    $font = [System.Drawing.Font]::new('Segoe UI', 21, 'Bold', 'Pixel')
    $width = [int][Math]::Ceiling($draw.MeasureString($label, $font).Width) + 16
    $labelY = $top + $oy
    $labelX = $left + $ox
    $lineStart = if ($tx -lt $ox) { $labelX } else { $labelX + $width }
    $draw.DrawLine($pen, $lineStart, ($labelY + 15), ($left + $tx), ($top + $ty))
    $draw.FillEllipse($dot, ($left + $tx - 4), ($top + $ty - 4), 8, 8)
    $draw.FillRectangle($fill, $labelX, $labelY, $width, 32)
    $draw.DrawString($label, $font, $dot, ($labelX + 8), ($labelY + 2))
    $font.Dispose()
    $fill.Dispose()
    $dot.Dispose()
    $pen.Dispose()
}

function Arrow($left, $top, $x1, $y1, $x2, $y2, $hex) {
    $pen = [System.Drawing.Pen]::new((Color $hex), 4)
    $head = [System.Drawing.Drawing2D.AdjustableArrowCap]::new(5, 6, $true)
    $pen.CustomEndCap = $head
    $draw.DrawLine($pen, ($left + $x1), ($top + $y1), ($left + $x2), ($top + $y2))
    $head.Dispose()
    $pen.Dispose()
}

$left = 24
$right = 1008
$top = 124
$bottom = 716
$short = '#8ee8e2'
$long = '#ffcf8e'
Text 'ECCO tool orientation' 24 17 40 '#f4f8fc' -Bold
Text 'The long sensor pads sit deeper in the well. Mud outside the tool moves upward toward the short, twisted pads.' 25 67 24 '#c8d5df'

Panel (Join-Path $section1 '01_S01_oriented_tool_f0238.png') $left $top 'S01 · Descent' 'Frame 238'
Callout $left $top 'Short, twisted pads' 557 226 489 268 $short
Callout $left $top 'Long sensor pads' 557 340 482 332 $long
Arrow $left $top 366 330 366 218 '#e3f5fa'
Text 'Toward surface' ($left + 227) ($top + 258) 19 '#e3f5fa'

Panel (Join-Path $section1 '03_S02_wall_and_echo_f0333.png') $right $top 'S02 · Echo at the sensor face' 'Frame 333'
Callout $right $top 'Corrected sensor face' 715 337 654 293 $long
Callout $right $top 'Echo returns to the sensor' 32 297 421 266 '#e7b5f8'

Panel (Join-Path $section4 'S04_opening_corrected_f0001.png') $left $bottom 'S04 · Casing' 'Frame 1'
Callout $left $bottom 'Short, twisted pads' 372 248 210 316 $short
Callout $left $bottom 'Long sensor pads' 442 421 287 405 $long
Arrow $left $bottom 142 268 79 180 '#e3f5fa'
Text 'Toward surface' ($left + 128) ($bottom + 150) 19 '#e3f5fa'

Panel (Join-Path $section5 $s05.still.file) $right $bottom 'S05 · External mud flow' 'Frame 205 · Wider proof view'
$anchors = $s05.still.proof_anchors_normalized_from_top_left
$sensor = @([int]($anchors.straight_sensor_pad[0] * 960), [int]($anchors.straight_sensor_pad[1] * 540))
$twist = @([int]($anchors.twisted_pad_band[0] * 960), [int]($anchors.twisted_pad_band[1] * 540))
$axisFrom = @([int]($anchors.uphole_axis[0][0] * 960), [int]($anchors.uphole_axis[0][1] * 540))
$axisTo = @([int]($anchors.uphole_axis[1][0] * 960), [int]($anchors.uphole_axis[1][1] * 540))
Callout $right $bottom 'Short, twisted pads' 39 109 $twist[0] $twist[1] $short
Callout $right $bottom 'Long sensor pads' 614 395 $sensor[0] $sensor[1] $long
Arrow $right $bottom ($axisFrom[0] + 115) ($axisFrom[1] - 72) ($axisTo[0] + 115) ($axisTo[1] - 72) $long
Text 'Mud toward surface' ($right + 650) ($bottom + 117) 19 $long

$path = Join-Path $PSScriptRoot 'ECCO-063_orientation-stills.png'
$canvas.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
$draw.Dispose()
$canvas.Dispose()
