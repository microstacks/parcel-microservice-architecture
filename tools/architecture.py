"""Render the single-canvas service map. Run python3 tools/architecture.py."""
from pathlib import Path
from html import escape
a=[]
put=a.append
ink='#192b44'; muted='#526581'; blue='#1475b3'; teal='#087e77'; orange='#ce6509'; purple='#6850cf'; pink='#bb3978'
put('''<svg xmlns="http://www.w3.org/2000/svg" width="2000" height="1540" viewBox="0 0 2000 1540" role="img" aria-labelledby="title desc">
<title id="title">Parcel Commerce — Microservices architecture</title>
<desc id="desc">Nginx routes browser requests to an API gateway. Consul discovers eight services. Orders publishes RabbitMQ events to shipping and notifications. Jaeger receives traces and Logstash indexes logs in Elasticsearch for Kibana.</desc>
<style>text{font-family:Arial,Helvetica,sans-serif} .icon{stroke:#192b44;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round;fill:none}</style>
<rect width="2000" height="1540" fill="#fff"/>''')
def text(x,y,s,size=18,c=ink,b=500,anchor='middle',extra=''):
 put(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{b}" fill="{c}" text-anchor="{anchor}" {extra}>{escape(s)}</text>')
def rect(x,y,w,h,fill='white',stroke='none',r=14,sw=2):
 put(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
icons={
'web':'<rect x="3" y="8" width="58" height="44" rx="5" fill="#d6edff"/><path d="M3 19H61M10 14h1m5 0h1m5 0h1M21 59h22M32 52v7"/><path d="M12 43V33h7v10zm13 0V28h7v15zm13 0V24h7v19z" fill="#6d63f8"/>',
'nginx':'<path fill="#33c892" d="M32 2 59 17v31L32 63 5 48V17Z"/><path stroke="white" stroke-width="7" d="M21 46V18l22 28V18"/>',
'gateway':'<path d="M10 32h20V11h19M30 32h19M30 32v21h19"/><rect x="2" y="20" width="16" height="24" rx="3" fill="#aa99ff"/>'+''.join(f'<rect x="46" y="{y}" width="14" height="14" rx="3" fill="{c}"/>' for y,c in [(4,'#ffd060'),(25,'#5bc1f5'),(46,'#57d7b4')]),
'consul':'<path d="M42 13a22 22 0 1 0 0 38" stroke="#dd4c91" stroke-width="10"/><circle cx="32" cy="32" r="7" fill="#f78fbf"/>'+''.join(f'<circle cx="{x}" cy="{y}" r="2" fill="#d94390" stroke="none"/>' for x,y in [(45,24),(45,32),(45,40),(52,20),(52,28),(52,36),(52,44),(59,24),(59,32),(59,40)]),
'customers':'<circle cx="32" cy="32" r="29" fill="#cce5ff"/><path d="M11 52Q14 38 32 38T53 52Q32 71 11 52" fill="#ff856e"/><rect x="20" y="12" width="24" height="30" rx="12" fill="#ffd4a8"/><path d="M19 28Q14 6 33 9Q48 10 45 29L36 19Q32 25 19 28" fill="#394565"/>',
'catalog':'<path d="M3 7h8l8 36h34" /><path d="M14 15h46l-6 21H19Z" fill="#a9e1ed"/><path d="M27 15l2 21m15-21-2 21M17 25h40"/><circle cx="24" cy="53" r="5" fill="#7896b3"/><circle cx="48" cy="53" r="5" fill="#7896b3"/><circle cx="48" cy="31" r="10" fill="#ffe39a"/><path d="M55 39l7 8" stroke-width="5"/>',
'orders':'<rect x="10" y="8" width="40" height="51" rx="5" fill="#cbe4ef"/><rect x="21" y="3" width="18" height="10" rx="3" fill="#ffce68"/><path d="M17 23l3 3 5-6m5 4h12M17 34l3 3 5-6m5 4h12M17 45l3 3 5-6"/><circle cx="48" cy="47" r="14" fill="#55d5a0"/><path d="M41 47l5 5 9-10"/>',
'inventory':'<path d="M7 23v35h50V23" fill="#acbcce"/><path d="M2 23 32 5 62 23Z" fill="#8292b1"/><path d="M15 58V30h34v28" fill="white"/><path fill="#ffca69" d="M15 58V44h17v14zm17 0V44h17v14zM24 44V30h17v14z"/><path d="M32 31v5M23 45v5m18-5v5"/>',
'payments':'<rect x="2" y="10" width="56" height="39" rx="6" fill="#63b5f4"/><path d="M2 19h56v7H2Z" fill="#425279"/><path d="M10 36h11"/><circle cx="47" cy="46" r="15" fill="#ffce56"/><path d="M52 40h-7a3 3 0 0 0 0 6h4a3 3 0 0 1 0 6h-7m5-15v18"/>',
'recs':'<path d="M24 45C24 35 13 32 13 22a18 18 0 1 1 36 0c0 10-11 13-11 23Z" fill="#ffdc63"/><path d="M24 50h14m-13 5h12m-9 5h6m-3-16V28l-6-6m6 6 6-6M6 16l-4-2M7 29l-5 2m54-2 5 2m-7-20h8m-4-4v8"/>',
'queue':'<path d="M11 15h42a9 17 0 0 1 0 34H11Z" fill="#ffae54"/><ellipse cx="11" cy="32" rx="9" ry="17" fill="#ffdb94"/><path d="M24 15a9 17 0 0 1 0 34M37 15a9 17 0 0 1 0 34" stroke-dasharray="3 4"/>',
'shipping':'<path d="M6 45V12h33v33Z" fill="#ffd16c"/><path d="M39 21h12l10 14v10H39Z" fill="#ff8778"/><path d="M45 23v10h14" fill="#c1ebff"/><path d="M2 22h15M2 30h11M2 38h15"/><circle cx="18" cy="48" r="7" fill="#8297b3"/><circle cx="49" cy="48" r="7" fill="#8297b3"/>',
'notifications':'<circle cx="32" cy="52" r="7" fill="#ffae43"/><circle cx="32" cy="10" r="5" fill="#ffae43"/><path d="M9 49c0-7 6-7 6-21a17 17 0 0 1 34 0c0 14 6 14 6 21Z" fill="#ffcf54"/><path d="M6 26q0-10 7-15M58 26q0-10-7-15"/>',
'jaeger':'<path d="M9 10v40h18M9 31h15M30 31v21h12"/><rect x="4" y="6" width="53" height="11" rx="4" fill="#a28bff"/><rect x="19" y="26" width="31" height="11" rx="4" fill="#56d4bc"/><rect x="35" y="46" width="25" height="11" rx="4" fill="#ffa967"/>',
'logstash':'<path d="M4 9h56L39 35v17l-14 7V35Z" fill="#f5d16d"/><path d="M16 18h32M23 26h18"/>',
'es':'<path d="M8 14v36a24 10 0 0 0 48 0V14" fill="#8bd8e6"/><ellipse cx="32" cy="14" rx="24" ry="10" fill="#caeff6"/><path d="M8 29a24 10 0 0 0 48 0M8 42a24 10 0 0 0 48 0"/>',
'kibana':'<rect x="3" y="7" width="58" height="50" rx="5" fill="#def1fb"/><path d="M12 48V36h8v12zm15 0V26h8v22zm15 0V16h8v32z" fill="#54ccb0"/><path d="M10 26l12-9 7 2L40 11" stroke="#dd4c91"/>'
}

icons["postgres"]=icons["es"].replace("#8bd8e6","#6eafe7")
icons["mongodb"]='<path d="M32 3Q-1 37 32 57Q63 38 32 3Z" fill="#66cf8d"/><path d="M32 20v42"/>'
icons["redis"]=''.join(f'<path d="M4 {y}l28-11 28 11v6L32 {y+18} 4 {y+6}Z" fill="#f87176"/><path d="M4 {y}l28 12 28-12"/>' for y in (35,24,13))+'<ellipse cx="32" cy="13" rx="8" ry="4" fill="white"/>'
db="#265593"
cache="#d64a50"
styles={
 "http":(blue,"none","HTTP / REST"),
 "registry":(teal,"3 6","Consul discovery"),
 "events":(orange,"10 6","AMQP events"),
 "database":(db,"none","Database I/O"),
 "cache":(cache,"6 6","Redis cache"),
 "traces":(purple,"13 5","OTLP traces"),
 "logs":(pink,"3 5","TCP logs"),
}
for key,(color,_,_) in styles.items():
 put(f'<marker id="arrow-{key}" orient="auto" refX="12" refY="6" markerWidth="13" markerHeight="12" markerUnits="userSpaceOnUse"><path d="M0 0 13 6 0 12Z" fill="{color}"/></marker>')

def edge(src,dst,d,kind="http"):
 color,dash,label=styles[kind]
 group = "index" if dst == "elasticsearch" else kind
 put(f'<path data-edge="{src} {dst}" data-kind="{group}" d="{d}" fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="{dash}" marker-end="url(#arrow-{kind})"><title>{src} → {dst} · {label}</title></path>')

def node(key,x,y,name,sub,icon=None,color=ink,fill="white",w=234):
 put(f'<g data-node="{key}">')
 rect(x-w/2,y-70,w,150,'#e3eaf3')
 rect(x-w/2,y-75,w,150,fill,color,17,2.6)
 put(f'<g class="icon" transform="translate({x-29} {y-65}) scale(.91)">{icons[icon or key]}</g>')
 text(x,y+24,name,22 if len(name)>14 else 25,ink,700)
 text(x,y+52,sub,18,muted)
 put('</g>')

def label(x,y,value,color=blue):
 w=len(value)*10+22
 rect(x-w/2,y-15,w,29,'white',r=6)
 text(x,y+6,value,18,color,700)
put('<g transform="translate(44 32) scale(1.55)"><path fill="#6554ec" d="M17 0 33 9 17 18 1 9Z"/><path fill="#877aff" d="M1 12 15.5 20 15.5 36 1 28Z"/><path fill="#4434c6" d="M33 12 18.5 20 18.5 36 33 28Z"/></g>')
text(112,74,"Parcel Commerce",44,ink,700,"start")
text(540,73,"Microservices architecture and dependency flows",34,muted,500,"start")
rect(1630,32,327,55,'#eeebff',r=24)
text(1793,67,"19 services  ·  63 connections",21,purple,700)
rect(40,107,1920,62,'#f4f7fb',r=13)
for x,(key,(color,dash,title)) in zip([68,347,669,958,1232,1494,1743],styles.items()):
 put(f'<path d="M{x} 138h59" stroke="{color}" stroke-width="3" stroke-dasharray="{dash}" marker-end="url(#arrow-{key})"/>')
 text(x+74,145,title,20,ink,600,"start")

# Upper telemetry lanes enter opposite collectors. Every path has its own endpoints.
top=["customers","payments","inventory","catalog"]
edge("gateway","jaeger","M894 332L878 337H60Q42 337 42 355V713","traces")
edge("gateway","logstash","M1106 332L1122 337H1940Q1958 337 1958 355V713","logs")
for i,key in enumerate(top):
 x=520+320*i
 left=210-i*35
 right=1790+(3-i)*35
 edge(key,"jaeger",f"M{x-50} 455V{448-i*16}H{left+15}q-15 0-15 15V713","traces")
 edge(key,"logstash",f"M{x+50} 455V{440-(3-i)*16}H{right-15}q15 0 15 15V713","logs")
edge("orders","jaeger","M403 790H269","traces")
edge("recommendations","logstash","M1597 790H1731","logs")
edge("orders","logstash","M637 846L680 901H1670Q1700 901 1735 849","logs")
edge("recommendations","jaeger","M1363 846L1320 922H330Q290 922 265 849","traces")
edge("shipping","jaeger","M403 1060H156V870","traces")
edge("notifications","logstash","M1597 1060H1683V838H1731","logs")
edge("shipping","logstash","M568 1135V1197H1714V864H1731","logs")
edge("notifications","jaeger","M1432 1135V1177H200V870","traces")

# Databases and shared cache.
for name,path in {
 "customers":"M435 605V636H363V1247H442V1283",
 "payments":"M782 605V1223H553V1283",
 "inventory":"M1210 605V1236H587V1283",
 "orders":"M600 865V960H658V1210H520V1283",
 "shipping":"M482 1135V1283",
}.items():edge(name,"postgres",path,"database")
edge("catalog","mongodb","M1560 605V630H1630V1240H1522V1283","database")
edge("notifications","mongodb","M1480 1135V1283","database")
for name,path in {
 "customers":"M580 605V620H680V1257H926V1283",
 "orders":"M620 865L706 950V1245H948V1283",
 "shipping":"M637 1100L879 1322",
 "payments":"M815 605V1180L979 1283",
 "inventory":"M1185 605V1180L1021 1283",
 "catalog":"M1420 605V620H1320V1257H1074V1283",
 "recommendations":"M1378 865L1294 950V1245H1052V1283",
 "notifications":"M1363 1100L1121 1322",
}.items():edge(name,"redis",path,"cache")

# Registry and runtime HTTP calls.
for name,path in {
 "gateway":"M1000 335V713",
 "customers":"M536 605L883 747",
 "payments":"M874 605L948 713",
 "inventory":"M1126 605L1052 713",
 "catalog":"M1464 605L1117 747",
 "orders":"M637 790H881",
 "recommendations":"M1363 790H1119",
 "shipping":"M637 1002L911 868",
 "notifications":"M1363 1002L1089 868",
}.items():edge(name,"consul",path,"registry")
edge("browser","web","M345 250H498")
edge("web","gateway","M735 250H881")
for name,path in {
 "shipping":"M900 335V347H304V1020H401",
 "orders":"M924 335V361H332V751H401",
 "notifications":"M1100 335V347H1696V1019H1599",
 "recommendations":"M1076 335V361H1668V751H1599",
 "customers":"M949 335V371H520V453",
 "payments":"M974 335V384H840V453",
 "inventory":"M1026 335V384H1160V453",
 "catalog":"M1051 335V371H1480V453"
}.items():edge("gateway",name,path)
edge("orders","customers","M470 715V610")
edge("orders","payments","M558 715L763 610")
edge("orders","inventory","M595 715V651H1080V610")
edge("orders","catalog","M622 715V676H1398V610")
edge("recommendations","inventory","M1490 715V699H1248V610")
edge("recommendations","orders","M1414 865V947H552V870")
edge("orders","rabbitmq","M500 865V965H1000V983","events")
edge("rabbitmq","shipping","M883 1060H639","events")
edge("rabbitmq","notifications","M1117 1060H1361","events")
edge("logstash","elasticsearch","M1850 865V983")
edge("kibana","elasticsearch","M1850 1285V1140")

node("browser",228,250,"Web client","Desktop & mobile","web")
node("web",618,250,"Nginx","Web UI  ·  :8080","nginx")
node("gateway",1000,260,"API gateway","Flask + Waitress",color=blue,fill="#edf7ff")
node("customers",520,530,"Customers","Profiles")
node("payments",840,530,"Payments","Simulated charges")
node("inventory",1160,530,"Inventory","Stock & reservations")
node("catalog",1480,530,"Product catalog","Products & pricing")
node("orders",520,790,"Orders","Checkout & outbox",color=blue,fill="#edf7ff")
node("consul",1000,790,"Consul","Service registry  ·  :8500",color=teal,fill="#e3faf4")
node("recommendations",1480,790,"Recommendations","Product rankings","recs")
node("shipping",520,1060,"Shipping","Tracking")
node("rabbitmq",1000,1060,"RabbitMQ","Paid order events","queue",orange,"#fff5e6")
node("notifications",1480,1060,"Notifications","In-app messages")
node("jaeger",150,790,"Jaeger","Traces  ·  :16686",color=purple,fill="#f1edff")
node("logstash",1850,790,"Logstash","Log ingestion",color=pink,fill="#fff0f5")
node("elasticsearch",1850,1060,"Elasticsearch","Log index","es",pink,"#fff0f5")
node("kibana",1850,1360,"Kibana","Discover  ·  :5601",color=pink,fill="#fff0f5")
node("postgres",520,1360,"PostgreSQL","5 private databases",color=db,fill="#eaf5ff")
node("mongodb",1480,1360,"MongoDB","2 private databases",color=db,fill="#eaf9f0")
node("redis",1000,1360,"Redis","Shared TTL cache",color=cache,fill="#fff1ef")
for x,y,s in [(422,250,"HTTP"),(808,250,"/api"),(1850,928,"Index"),(1850,1209,"Query")]: label(x,y,s)
label(742,1029,"AMQP",orange)
label(1250,1029,"AMQP",orange)
text(1520,233,"Docker Compose",26,ink,700)
text(1520,267,"Service discovery · REST · Event messaging",21,muted)
text(1000,1501,"Arrows point from caller to dependency, or from producer to consumer. Health probes and one-time setup jobs are omitted.",20,muted)
put("</svg>")
Path(__file__).resolve().parents[1].joinpath("docs/architecture.svg").write_text("\n".join(a)+"\n")
