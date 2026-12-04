export const THEMES=[
{id:"black-red",label:"Noir & rouge",mascot:"/themes/black-red.png",colors:["#171214","#ef5b43"]},
{id:"black-green",label:"Noir & vert",mascot:"/themes/black-green.png",colors:["#111713","#69c83f"]},
{id:"black-white",label:"Noir & blanc",mascot:"/themes/black-white.png",colors:["#121214","#eee6d8"]},
{id:"black-blue",label:"Noir & bleu",mascot:"/themes/black-blue.png",colors:["#10131c","#4084ff"]},
{id:"red-white",label:"Rouge & blanc",mascot:"/themes/red-white.png",colors:["#4b1717","#f0e4d5"]},
{id:"red-blue",label:"Rouge & bleu",mascot:"/themes/red-blue.png",colors:["#b52e31","#347deb"]},
{id:"red-green",label:"Rouge & vert",mascot:"/themes/red-green.png",colors:["#b92d29","#68b33f"]},
{id:"blue-green",label:"Bleu & vert",mascot:"/themes/blue-green.png",colors:["#2488d7","#55c94d"]},
{id:"blue-white",label:"Bleu & blanc",mascot:"/themes/blue-white.png",colors:["#649de6","#eee8dd"]},
{id:"green-white",label:"Vert & blanc",mascot:"/themes/green-white.png",colors:["#46a853","#efe4cf"]},
{id:"multicolor",label:"Multicolore",mascot:"/themes/multicolor.png",colors:["#eb4c3d","#4d8cff","#63bd4a","#ece3d7"]},
{id:"artifact",label:"Artefact",mascot:"/themes/artifact.png",colors:["#383c40","#b7b0a3"]},
]as const;
export type ThemeId=typeof THEMES[number]["id"];
export const DEFAULT_THEME:ThemeId="black-red";
export function isThemeId(value:string):value is ThemeId{return THEMES.some(theme=>theme.id===value)}
export function getTheme(value:string){return THEMES.find(theme=>theme.id===value)||THEMES[0]}
