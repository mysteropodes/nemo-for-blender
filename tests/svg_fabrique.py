"""Fabrique trois SVG écrits comme le font Illustrator, Figma et Inkscape, pour les essais"""
import os
T = {}
def w(n, t): T[n] = t
def ecrire(d):
    os.makedirs(d, exist_ok=True)
    for n, t in T.items():
        with open(os.path.join(d, n), "w", encoding="utf-8") as f: f.write(t)
# façon Illustrator : styles CSS, ids encodés, découpe, dégradés, texte en tspan, entité dans l'en-tête
w("illustrator.svg",'''<?xml version="1.0" encoding="utf-8"?>
<!-- Generator: Adobe Illustrator 28.0.0, SVG Export Plug-In . SVG Version: 6.00 Build 0)  -->
<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd" [
	<!ENTITY ns_svg "http://www.w3.org/2000/svg">
	<!ENTITY ns_ai "http://ns.adobe.com/AdobeIllustrator/10.0/">
]>
<svg version="1.1" id="Calque_1" xmlns:x="&ns_ai;" xmlns="&ns_svg;" xmlns:xlink="http://www.w3.org/1999/xlink" x="0px" y="0px" viewBox="0 0 800 500" style="enable-background:new 0 0 800 500;" xml:space="preserve">
<style type="text/css">
	.st0{fill:#FDE7C4;}
	.st1{clip-path:url(#SVGID_00000012345_);}
	.st2{fill:url(#Ciel_00000098_);}
	.st3{fill:none;stroke:#1D1D1B;stroke-width:12;stroke-linecap:round;stroke-linejoin:round;stroke-miterlimit:10;}
	.st4{fill:#E94E1B;stroke:#1D1D1B;stroke-width:4;stroke-miterlimit:10;}
	.st5{font-family:'Helvetica-Bold';} .st6{font-size:48px;} .st7{fill:#1D1D1B;}
	.st8{opacity:0.5;fill:#36A9E1;}
</style>
<rect class="st0" width="800" height="500"/>
<g id="Paysage_x5F_fond"><g><defs><rect id="SVGID_1_" x="60" y="60" width="300" height="220"/></defs>
<clipPath id="SVGID_00000012345_"><use xlink:href="#SVGID_1_" style="overflow:visible;"/></clipPath><g class="st1">
<linearGradient id="Ciel_00000098_" gradientUnits="userSpaceOnUse" x1="210" y1="60" x2="210" y2="280"><stop offset="0" style="stop-color:#009FE3"/><stop offset="1" style="stop-color:#FFFFFF"/></linearGradient>
<rect x="20" y="20" class="st2" width="400" height="300"/><circle class="st4" cx="350" cy="250" r="80"/></g></g></g>
<path id="Vague" class="st3" d="M420,120c40-60,80-60,120,0s80,60,120,0s60-60,80-20"/>
<path id="Beignet" class="st4" d="M560,200c44.2,0,80,35.8,80,80s-35.8,80-80,80s-80-35.8-80-80S515.8,200,560,200z M560,250c-16.6,0-30,13.4-30,30s13.4,30,30,30s30-13.4,30-30S576.6,250,560,250z"/>
<ellipse class="st8" cx="640" cy="300" rx="90" ry="60"/>
<text transform="matrix(1 0 0 1 60 420)"><tspan x="0" y="0" class="st7 st5 st6">Bonjour </tspan><tspan x="0" y="52" class="st7 st5 st6">Illustrator</tspan></text>
</svg>''')
# façon Figma : tout en attributs, filtres d'ombre, masque, dégradés objectBoundingBox/userSpace, fill-rule, clip0
w("figma.svg",'''<svg width="800" height="500" viewBox="0 0 800 500" fill="none" xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">
<g id="Frame 1" clip-path="url(#clip0_1_2)"><rect width="800" height="500" fill="white"/>
<g id="Card" filter="url(#filter0_d_1_2)"><rect x="60" y="60" width="300" height="200" rx="24" fill="url(#paint0_linear_1_2)"/></g>
<g id="Mask group"><mask id="mask0_1_2" style="mask-type:alpha" maskUnits="userSpaceOnUse" x="420" y="60" width="200" height="200"><circle cx="520" cy="160" r="100" fill="#D9D9D9"/></mask><g mask="url(#mask0_1_2)"><rect id="Photo" x="420" y="60" width="200" height="200" fill="#7B61FF"/><rect x="420" y="160" width="200" height="100" fill="#FFC700"/></g></g>
<path id="Icon" fill-rule="evenodd" clip-rule="evenodd" d="M80 320H220V440H80V320ZM120 350V410H180V350H120Z" fill="#0ACF83"/>
<path id="Vector" d="M280 330C330 290 380 450 440 340" stroke="#F24E1E" stroke-width="10" stroke-linecap="round" stroke-dasharray="30 20"/>
<rect id="Border" x="501" y="321" width="238" height="118" rx="19" stroke="url(#paint1_radial_1_2)" stroke-width="2"/>
<text id="Label" fill="black" xml:space="preserve" style="white-space: pre" font-family="Inter" font-size="32" font-weight="bold" letter-spacing="0em"><tspan x="520" y="391.636">Bouton</tspan></text></g>
<defs><filter id="filter0_d_1_2" x="40" y="50" width="340" height="240" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB"><feFlood flood-opacity="0" result="BackgroundImageFix"/><feColorMatrix in="SourceAlpha" type="matrix" values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 127 0" result="hardAlpha"/><feOffset dy="10"/><feGaussianBlur stdDeviation="10"/><feColorMatrix type="matrix" values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0.25 0"/><feBlend mode="normal" in2="BackgroundImageFix" result="effect1_dropShadow_1_2"/><feBlend mode="normal" in="SourceGraphic" in2="effect1_dropShadow_1_2" result="shape"/></filter>
<linearGradient id="paint0_linear_1_2" x1="60" y1="60" x2="360" y2="260" gradientUnits="userSpaceOnUse"><stop stop-color="#FF7262"/><stop offset="1" stop-color="#A259FF" stop-opacity="0.8"/></linearGradient>
<radialGradient id="paint1_radial_1_2" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(620 380) rotate(90) scale(60 120)"><stop stop-color="#1ABCFE"/><stop offset="1" stop-color="#0D47A1"/></radialGradient>
<clipPath id="clip0_1_2"><rect width="800" height="500" fill="white"/></clipPath></defs></svg>''')
# façon Inkscape : mm, calques, style en attribut, transform de calque, use avec clone, sodipodi, flowRoot absent
w("inkscape.svg",'''<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<svg width="200mm" height="125mm" viewBox="0 0 200 125" version="1.1" id="svg1" inkscape:version="1.3" sodipodi:docname="essai.svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns="http://www.w3.org/2000/svg" xmlns:svg="http://www.w3.org/2000/svg">
<sodipodi:namedview id="namedview1" pagecolor="#ffffff" inkscape:document-units="mm"/>
<defs id="defs1"><linearGradient id="linearGradient5"><stop style="stop-color:#ffcc00;stop-opacity:1" offset="0"/><stop style="stop-color:#d40000;stop-opacity:1" offset="1"/></linearGradient><linearGradient inkscape:collect="always" xlink:href="#linearGradient5" id="linearGradient6" x1="20" y1="30" x2="70" y2="30" gradientUnits="userSpaceOnUse"/></defs>
<g inkscape:label="Fond" inkscape:groupmode="layer" id="layer1"><rect style="fill:#eef2f5;stroke:none" id="rect1" width="200" height="125" x="0" y="0"/></g>
<g inkscape:label="Dessin" inkscape:groupmode="layer" id="layer2" transform="translate(5,5)"><rect style="fill:url(#linearGradient6);fill-opacity:1;stroke:#000000;stroke-width:1.5;stroke-linejoin:round" id="boite" width="50" height="35" x="20" y="12" ry="5"/>
<path style="fill:#2a7fff;stroke:#00112b;stroke-width:1" d="m 110,20 8,16 18,3 -13,13 3,18 -16,-8 -16,8 3,-18 -13,-13 18,-3 z" id="etoile" inkscape:label="Étoile" sodipodi:nodetypes="ccccccccccc"/>
<use x="0" y="0" xlink:href="#etoile" id="use1" transform="matrix(0.6,0.2,-0.2,0.6,110,30)" style="fill:#ff0000"/>
<circle style="fill:none;stroke:#008033;stroke-width:3;stroke-dasharray:6, 3;stroke-dashoffset:0" id="rond" cx="45" cy="80" r="20"/>
<text xml:space="preserve" style="font-size:10.5833px;font-family:sans-serif;fill:#333333;stroke-width:0.26" x="80" y="95" id="text1"><tspan sodipodi:role="line" id="tspan1" x="80" y="95">Inkscape</tspan></text></g>
<g inkscape:label="Caché" inkscape:groupmode="layer" id="layer3" style="display:none"><rect width="200" height="125" fill="#f0f"/></g></svg>''')
