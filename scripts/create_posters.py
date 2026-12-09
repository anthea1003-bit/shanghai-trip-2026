"""Create original vector poster artwork; never modifies user postcard images."""
from pathlib import Path
OUT = Path(__file__).resolve().parents[1] / 'assets/placeholders'
OUT.mkdir(exist_ok=True, parents=True)
cream='#f3e6c8'; ink='#204b46'; red='#b74431'; gold='#d7a650'; water='#85a99b'
def svg(name, content, bg=cream):
    s=f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 700" role="img">
<defs><pattern id="grain" width="7" height="9" patternUnits="userSpaceOnUse"><circle cx="1" cy="2" r=".6" fill="{ink}" opacity=".13"/><circle cx="5" cy="6" r=".5" fill="{cream}" opacity=".7"/></pattern><pattern id="tiles" width="34" height="18" patternUnits="userSpaceOnUse"><path d="M0 18Q17 -5 34 18" fill="none" stroke="{cream}" stroke-width="2" opacity=".4"/></pattern></defs>
<path fill="{bg}" d="M0 0h1200v700H0z"/>{content}<path fill="url(#grain)" d="M0 0h1200v700H0z"/>
<path d="M24 24h1152v652H24z" fill="none" stroke="{cream}" stroke-width="3"/>
</svg>'''
    (OUT/f'{name}.svg').write_text(s)
def ripples(y=550):
    return ''.join(f'<path d="M{x} {y+j*31}h{80+(j%2)*30}" stroke="{cream}" stroke-width="3" opacity=".65"/>' for j in range(4) for x in range(50+(j%2)*60,1200,180))
def pavilion(x,y,s=1):
    return f'''<g transform="translate({x} {y}) scale({s})"><path d="M-150 0Q-70 -12 0 -72Q70 -12 150 0L130 18H-130z" fill="{ink}"/><path d="M-150 0Q0 30 150 0" stroke="{gold}" stroke-width="8" fill="none"/><path d="M-110 18h220v150h-220z" fill="{red}"/><path d="M-84 32h168v110H-84z" fill="{cream}"/><path d="M-84 70H84M-84 108H84M-42 32v110M0 32v110M42 32v110" stroke="{ink}" stroke-width="6"/><path d="M-130 168h260v18h-260z" fill="{ink}"/></g>'''
def tree(x,y,s=1):
    return f'<g transform="translate({x} {y}) scale({s})"><path d="M0 0v-180M0 -55l-55 -60M0 -100l45 -60" fill="none" stroke="{ink}" stroke-width="13"/><path d="M-90 -170l25 -70 75 20 55 -35 60 65 -35 65 -80 18 -75 -15z" fill="{gold}"/><path d="M-55 -200l42 12 35 -30 25 38 37 -5 -13 40 -46 8 -40 -17 -43 8z" fill="{red}"/></g>'
svg('cover', f'''<circle cx="885" cy="164" r="112" fill="{red}"/>
<path d="M0 500L190 461 360 495 520 450 700 478 900 438 1200 475V700H0z" fill="{water}"/>
<path d="M0 510L90 490V330h85v-75h70v220l82 8V310h78v190H0z" fill="{ink}"/>
<path d="M740 470V255h38v-70h16v-90h7v90h16v70h37v215M875 470V310h48v-52h17v52h48v160M1000 470V237l44 -48 44 48v233M1110 470V325h70v145" fill="{ink}"/>
<circle cx="796" cy="265" r="45" fill="{gold}"/><circle cx="797" cy="195" r="18" fill="{red}"/>
{pavilion(520,332,1.3)}{ripples(555)}
<path d="M80 100h260M80 115h180" stroke="{ink}" stroke-width="4"/>
<path d="M465 560q100 -65 210 0l-30 24H490z" fill="{red}"/><path d="M565 548V475l61 71z" fill="{cream}"/>''')
# Garden seen through an octagonal window.
svg('day1', f'''<path d="M0 0h1200v700H0z" fill="{ink}"/>
<path d="M270 55H930L1110 205V495L930 645H270L90 495V205z" fill="{cream}" stroke="{gold}" stroke-width="14"/>
<circle cx="765" cy="205" r="96" fill="{red}"/>
<path d="M96 460Q350 365 560 454T1104 444V492L925 638H275L96 492z" fill="{water}"/>
<path d="M135 460l90 -110 72 32 83 -85 98 165zM810 473l80 -89 47 26 45 -55 72 115z" fill="{ink}"/>
{pavilion(586,306,1.1)}{tree(332,477,.85)}
<path d="M330 551H860M410 580h400" stroke="{cream}" stroke-width="4"/>
<g fill="none" stroke="{gold}" stroke-width="3" opacity=".8"><path d="M38 40h155v70H38zM1007 40h155v70h-155zM38 590h155v70H38zM1007 590h155v70h-155z"/><path d="M60 40v70M170 40v70M1030 40v70M1140 40v70M60 590v70M170 590v70M1030 590v70M1140 590v70"/></g>''')
# Canal and bridge with a line of old houses.
houses=''
for x,y,w,h in [(40,270,155,225),(210,320,135,175),(350,295,150,200),(800,287,160,208),(970,260,190,235)]:
    houses+=f'<path d="M{x} {y}h{w}v{h}h-{w}z" fill="{cream}"/><path d="M{x-15} {y}l{w/2+15} -58 {w/2+15} 58 -12 20h-{w+6}z" fill="{ink}"/><path d="M{x+24} {y+40}h35v48h-35zM{x+w-60} {y+40}h35v48h-35zM{x+45} {y+120}h45v{h-120}h-45z" fill="{red}"/>'
svg('day2',f'''<circle cx="590" cy="175" r="115" fill="{gold}"/>
<path d="M0 440h1200v260H0z" fill="{water}"/>{houses}
<path d="M342 517Q600 220 858 517H742Q600 335 458 517z" fill="{red}" stroke="{ink}" stroke-width="6"/>
<path d="M354 474Q600 200 846 474" fill="none" stroke="{cream}" stroke-width="12"/>
<path d="M470 367l20 50M540 325l10 48M610 313v48M680 329l-13 47M747 365l-23 44" stroke="{ink}" stroke-width="6"/>
{ripples(548)}{tree(1088,460,.9)}
<path d="M125 572h175l-27 23H150z" fill="{ink}"/>''')
# Suzhou Creek waterfront architecture.
windows=''.join(f'<path d="M{x} {y}h29v48h-29z" fill="{ink}"/>' for x in range(185,715,70) for y in [260,340,420])
svg('day3',f'''<path d="M0 515h1200v185H0z" fill="{water}"/>
<circle cx="944" cy="167" r="100" fill="{gold}"/>
<path d="M140 240h640v275H140z" fill="{red}"/><path d="M115 215h690v30H115zM150 180h620v35H150z" fill="{ink}"/>
{windows}<path d="M140 325h640M140 405h640" stroke="{cream}" stroke-width="6"/>
<path d="M0 514H1200M0 490H1200" stroke="{ink}" stroke-width="10"/>
<path d="M50 490v24M100 490v24M800 490v24M850 490v24M900 490v24M950 490v24M1000 490v24M1050 490v24M1100 490v24" stroke="{ink}" stroke-width="7"/>
{tree(905,479,1.08)}{tree(1100,479,.8)}{ripples(560)}
<path d="M30 145q45 -35 90 0M105 128q40 -30 80 0" fill="none" stroke="{ink}" stroke-width="5"/>''')
# Small favicon made locally.
(OUT.parent/'favicon.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="{cream}"/><path d="M8 26Q32 22 32 10Q36 22 56 26L52 32H12zM15 36h34v17H15z" fill="{red}"/></svg>')
print('Created 4 poster SVGs and favicon.')
