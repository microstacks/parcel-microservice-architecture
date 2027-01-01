"""Build a portrait documentation plate from the original Services diagram."""
from pathlib import Path
import xml.etree.ElementTree as ET

docs = Path(__file__).resolve().parents[1] / 'docs'
ET.register_namespace('', 'http://www.w3.org/2000/svg')
original = ET.parse(docs / 'architecture.svg').getroot()
plate = ET.Element('svg', width='980', height='1325',
                   viewBox='0 0 980 1325', role='img', **{'aria-labelledby':'title'})
ET.SubElement(plate, 'title', id='title').text = 'Microservice Architecture'
ET.SubElement(plate,'style').text = '''
text {font-family:-apple-system,system-ui,"Segoe UI",Arial,sans-serif}
.icon {stroke:#192b44;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round;fill:none}
'''
ink, soft = '#192b44', '#526581'
def box(x,y,w,h,fill,r=0,stroke='none'):
    ET.SubElement(plate,'rect',x=str(x),y=str(y),width=str(w),height=str(h),rx=str(r),fill=fill,stroke=stroke)
def text(x,y,value,size=13,weight=400,color=ink,align='start',**attrs):
    el=ET.SubElement(plate,'text',x=str(x),y=str(y),fill=color,**{'font-size':str(size),'font-weight':str(weight),'text-anchor':align},**attrs)
    el.text=value
    return el

box(0,0,980,1325,'#f6f8fc')
text(32,73,'Microservice Architecture',38,700,**{'letter-spacing':'-1.3'})
text(32,109,'Parcel Commerce on Docker Compose · 19 services · 63 connections',15,400,soft)
box(32.5,139.35,915,1133.4,'white',18,'#dfe5ef')
plate[-1].set('style','filter:drop-shadow(0px 6px 11px #192b4408)')
text(56,184,'Service diagram',20,700,'#182238')
text(924,182,'Service discovery · REST · Event messaging',13,400,soft,'end')
box(56,208,868,1,'#e3eaf3')
for marker in original.findall('{*}marker'):
    plate.append(marker)
box(56,228,868,80,'#f4f7fb',11)
legend = [n for n in original if n.get('marker-end') and not n.get('data-edge')]
labels = [n.text for n in original if n.get('y')=='145']
for i,(path,title) in enumerate(zip(legend,labels)):
    x,y=78+215*(i%4),252+32*(i//4)
    path.set('d','M0 0h61')
    path.set('transform',f'translate({x} {y}) scale(.60)')
    plate.append(path)
    text(x+47,y+4,title,13,600)

# Only the routed lines use independent horizontal and vertical scales.
sx,sy=.443,.69
def X(x): return 47+sx*x
def Y(y): return 203+sy*y
lines=ET.SubElement(plate,'g',transform=f'translate(47 203) scale({sx} {sy})')
for path in original.findall('.//*[@data-edge]'):
    lines.append(path)
for node in original.findall('.//*[@data-node]'):
    key=node.get('data-node')
    x=float(node[3].get('x'))
    y=float(node[3].get('y'))-24
    g=ET.SubElement(plate,'g',**{'data-node':key})
    for rect in node[:2]:
        rect.set('transform',f'translate(47 203) scale({sx} {sy})')
        g.append(rect)
    icon=node[2]
    icon.set('transform',f'translate({X(x)-17} {Y(y)-41}) scale(.54)')
    g.append(icon)
    title=node[3].text
    sub=node[4].text
    rows={'consul':['Service registry',':8500'],'inventory':['Stock &','reservations'],
          'elasticsearch':['Log index'],'notifications':['In-app messages'],
          'rabbitmq':['Paid order events']}.get(key,[sub])
    for offset,value,size,bold,col in [(11,title,10 if len(title)>14 else 12,700,ink)]+[
        (29+i*13,value,10,500,soft) for i,value in enumerate(rows)]:
        label=text(X(x),Y(y)+offset,value,size,bold,col,'middle')
        label.set('font-family','Arial')
        label.set('style','font-family:Arial,sans-serif')
        plate.remove(label)
        g.append(label)
for x,y,title in [(422,250,'HTTP'),(808,250,'/api'),(1850,928,'Index'),(1850,1209,'Query'),(742,1029,'AMQP'),(1250,1029,'AMQP')]:
    box(X(x)-20,Y(y)-9,40,18,'white',4)
    text(X(x),Y(y)+4,title,11,700,'#ce6509' if title=='AMQP' else '#1475b3','middle')
text(X(1510),Y(240),'Docker Compose',16,700,ink,'middle')
text(X(1510),Y(273),'Web client and service dependencies',12,400,soft,'middle')
text(56,1248,'Arrows point from caller to dependency or from event producer to consumer.',12,400,'#68748a')
assert len(lines)==63 and len(plate.findall('.//*[@data-node]'))==20
ET.ElementTree(plate).write(docs / 'microservice-architecture.svg',encoding='unicode')
