"""AQUA SCADA v3.0 — adquisición real por Modbus TCP / WiFi."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime
from copy import deepcopy
from time import monotonic
from comunicacion import leer
from threading import Thread
from queue import Queue, Empty
import ipaddress
import math
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from configuracion import *
from registro import exportar

class AquaScada(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('AQUA SCADA | Instrumentación Industrial — WIFI REAL')
        self.configure(bg=BG); self.geometry(f'{min(1320,self.winfo_screenwidth()-30)}x{min(800,self.winfo_screenheight()-80)}'); self.minsize(1060,700)
        self.specs=deepcopy(VARIABLES); self.latest=None; self.rows=[]; self.previous={}; self.running=False; self.started=None; self.elapsed=0.; self.limit=100; self.ms=1000
        self.variable=tk.StringVar(value='Temperatura'); self.graph=tk.StringVar(value='Línea'); self.quantity=tk.StringVar(value='100'); self.interval=tk.StringVar(value='1000'); self.window=tk.StringVar(value='100')
        self.host=tk.StringVar(value='192.168.4.1'); self.port=tk.StringVar(value='502'); self.unit=tk.StringVar(value='1')
        self.online=False; self.session=0; self.record_session=0; self.pending=False; self.poll_job=None; self.results=Queue(); self.endpoint=None; self.record_endpoint=None; self.connected_ok=False
        self.values={}; self.states={}; self.ranges={}
        self.setup_style(); self.build(); self.refresh(); self.protocol('WM_DELETE_WINDOW',self.close); self.after(50,self.process_results)
    def setup_style(self):
        s=ttk.Style(self); s.theme_use('clam'); s.configure('.',font=('Segoe UI',10),background=BG,foreground=FG)
        s.configure('TCombobox',fieldbackground='#20334b',background='#20334b',foreground=FG,arrowcolor=BLUE,bordercolor=BORDER,padding=5)
        s.map('TCombobox',fieldbackground=[('readonly','#20334b')],foreground=[('readonly',FG)],selectbackground=[('readonly','#20334b')],selectforeground=[('readonly',FG)])
        self.option_add('*TCombobox*Listbox.background','#20334b'); self.option_add('*TCombobox*Listbox.foreground',FG)
        s.configure('TNotebook',background=BG,borderwidth=0); s.configure('TNotebook.Tab',background=PANEL,foreground=MUTED,padding=(14,8)); s.map('TNotebook.Tab',background=[('selected','#25415e')],foreground=[('selected',FG)])
        s.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=FG,rowheight=25,borderwidth=0); s.configure('Treeview.Heading',background='#20334b',foreground=FG,font=('Segoe UI',9,'bold')); s.map('Treeview',background=[('selected','#285574')]); s.configure('Horizontal.TProgressbar',background='#38bdf8',troughcolor='#20334b',borderwidth=0)
    def label(self,p,t='',size=10,color=FG,bold=False,bg=PANEL,**kw): return tk.Label(p,text=t,font=('Segoe UI',size,'bold' if bold else 'normal'),bg=bg,fg=color,**kw)
    def panel(self,p): return tk.Frame(p,bg=PANEL,highlightbackground=BORDER,highlightthickness=1)
    def button(self,p,t,cmd,bg='#25415e',fg=FG): return tk.Button(p,text=t,command=cmd,bg=bg,fg=fg,activebackground='#355573',activeforeground=FG,relief='flat',font=('Segoe UI',10,'bold'),cursor='hand2',padx=9,pady=3)
    def entry(self,p,var): return tk.Entry(p,textvariable=var,bg='#20334b',fg=FG,insertbackground=FG,relief='flat',font=('Segoe UI',11))
    def combo(self,p,var,values): return ttk.Combobox(p,textvariable=var,values=values,state='readonly',width=13)
    def build(self):
        head=tk.Frame(self,bg=BG); head.pack(fill='x',padx=18,pady=(12,9)); self.label(head,'AQUA  /  SCADA',24,BLUE,True,BG).pack(side='left'); self.label(head,'  |  Calidad de agua para riego',13,FG,False,BG).pack(side='left'); self.label(head,'WIFI  •  MODBUS TCP',11,'#fbbf24',True,BG).pack(side='right')
        foot=tk.Frame(self,bg=BG); foot.pack(side='bottom',fill='x',padx=18,pady=7); self.label(foot,'UNIVERSIDAD NACIONAL DE PIURA  /  Instrumentación Industrial',9,MUTED,False,BG).pack(side='left'); self.label(foot,'v3.0  |  Mediciones recibidas del ESP32 • ECA D1',9,MUTED,False,BG).pack(side='right')
        body=tk.Frame(self,bg=BG); body.pack(fill='both',expand=True,padx=18); body.grid_columnconfigure(1,weight=1); body.grid_rowconfigure(0,weight=1)
        side=self.panel(body); side.grid(row=0,column=0,sticky='ns',padx=(0,10)); side.configure(width=250); side.pack_propagate(False)
        self.label(side,'01  /  COMUNICACIÓN',11,BLUE,True).pack(anchor='w',padx=12,pady=(10,4))
        self.label(side,'Dirección IPv4 del ESP32',9,MUTED).pack(anchor='w',padx=12)
        self.ip_entry=self.entry(side,self.host); self.ip_entry.pack(fill='x',padx=12,ipady=3)
        conn=tk.Frame(side,bg=PANEL); conn.pack(fill='x',padx=12,pady=4)
        for col,(label,var) in enumerate([('Puerto TCP',self.port),('Unit ID',self.unit)]):
            conn.columnconfigure(col,weight=1); self.label(conn,label,8,MUTED).grid(row=0,column=col,sticky='w'); e=self.entry(conn,var); e.configure(width=7); e.grid(row=1,column=col,sticky='ew',padx=(0,5)); setattr(self,'port_entry' if col==0 else 'unit_entry',e)
        self.connect_button=self.button(side,'Conectar ESP32',self.toggle_connection,'#075985'); self.connect_button.pack(fill='x',padx=12,pady=3)
        self.connlabel=self.label(side,'DESCONECTADO',9,MUTED,True,wraplength=220,justify='left'); self.connlabel.pack(anchor='w',padx=12,pady=(2,0))
        self.label(side,'02  /  ADQUISICIÓN',11,BLUE,True).pack(anchor='w',padx=12,pady=(9,3))
        self.label(side,'Intervalo de muestreo',9,MUTED).pack(anchor='w',padx=12); self.combo(side,self.interval,['100','200','500','1000','2000','5000']).pack(fill='x',padx=12,pady=(2,2)); self.label(side,'Milisegundos',8,MUTED).pack(anchor='w',padx=12)
        self.label(side,'Cantidad de lecturas',9,MUTED).pack(anchor='w',padx=12,pady=(4,2)); self.entry(side,self.quantity).pack(fill='x',padx=12,ipady=5); self.label(side,'100 a 1000 por registro',8,MUTED).pack(anchor='w',padx=12,pady=(2,5))
        self.button(side,'▶  Iniciar / continuar',self.start,'#075985').pack(fill='x',padx=12,pady=2); self.button(side,'Ⅱ  Pausar',self.pause).pack(fill='x',padx=12,pady=3); self.button(side,'■  Reiniciar registro',self.reset).pack(fill='x',padx=12,pady=3)
        self.button(side,'Exportar Excel  (.xlsx)',self.save,'#166534').pack(fill='x',padx=12,pady=(3,2)); self.button(side,'Configurar criterios',self.settings).pack(fill='x',padx=12,pady=3)
        self.progress=ttk.Progressbar(side,maximum=100); self.progress.pack(fill='x',padx=12,pady=(3,2)); self.count=self.label(side,'0 / 100 lecturas',10,FG,True); self.count.pack(anchor='w',padx=12)
        self.runlabel=self.label(side,'En espera',9,MUTED,wraplength=220); self.runlabel.pack(anchor='w',padx=12,pady=4)
        main=tk.Frame(body,bg=BG); main.grid(row=0,column=1,sticky='nsew'); main.grid_columnconfigure(0,weight=1); main.grid_rowconfigure(1,weight=1)
        cards=tk.Frame(main,bg=BG); cards.grid(row=0,column=0,sticky='ew',pady=(0,9));
        for i,n in enumerate(NAMES):
            cards.grid_columnconfigure(i,weight=1,uniform='card'); sp=self.specs[n]; card=self.panel(cards); card.grid(row=0,column=i,sticky='nsew',padx=(0,5 if i<4 else 0)); tk.Frame(card,bg=sp['color'],height=3).pack(fill='x'); self.label(card,n.upper(),10,FG,True).pack(anchor='w',padx=9,pady=(6,0)); self.label(card,sp['sensor'],8,MUTED).pack(anchor='w',padx=9); self.values[n]=self.label(card,'—',22,sp['color'],True); self.values[n].pack(anchor='w',padx=9,pady=(4,0)); self.ranges[n]=self.label(card,range_text(sp),9,MUTED); self.ranges[n].pack(anchor='w',padx=9); self.states[n]=self.label(card,'SIN DATOS',8,MUTED,True); self.states[n].pack(anchor='w',padx=9,pady=(5,4))
        tabs=ttk.Notebook(main); tabs.grid(row=1,column=0,sticky='nsew'); graph=self.panel(tabs); history=self.panel(tabs); alarms=self.panel(tabs); criteria=self.panel(tabs)
        for p,t in [(graph,'Tendencias'),(history,'Historial'),(alarms,'Alarmas'),(criteria,'Criterios y leyenda')]: tabs.add(p,text=t)
        bar=tk.Frame(graph,bg=PANEL); bar.pack(fill='x',padx=12,pady=9)
        for text,var,vals in [('Variable',self.variable,NAMES+['Todas']),('Gráfica',self.graph,['Línea','Barras','Puntos']),('Ventana',self.window,['25','50','100','200','1000'])]:
            self.label(bar,text,9,MUTED).pack(side='left',padx=(0,5)); c=self.combo(bar,var,vals); c.pack(side='left',padx=(0,10)); c.bind('<<ComboboxSelected>>',lambda e:self.draw())
        self.figure=Figure(figsize=(7,4),dpi=100,facecolor=PANEL); self.canvas=FigureCanvasTkAgg(self.figure,master=graph); self.canvas.get_tk_widget().configure(height=220,width=300); self.canvas.get_tk_widget().pack(fill='both',expand=True,padx=6,pady=(0,4))
        self.label(graph,'Límites: líneas discontinuas  |  Gráficas = lecturas recibidas durante el registro',9,MUTED).pack(anchor='w',padx=12,pady=(0,7))
        self.hist=self.make_table(history,['N°','Hora','t (s)']+NAMES,[50,105,65,110,75,115,90,90]); self.alarmtree=self.make_table(alarms,['Hora','Lectura','Variable','Valor','Estado'],[110,80,145,100,160]);
        for state,color in COLORS.items(): self.alarmtree.tag_configure(state,foreground=color)
        self.criteria=criteria; self.render_criteria()

    def make_table(self,p,cols,widths):
        frame=tk.Frame(p,bg=PANEL); frame.pack(fill='both',expand=True,padx=9,pady=9); frame.grid_rowconfigure(0,weight=1); frame.grid_columnconfigure(0,weight=1)
        tree=ttk.Treeview(frame,columns=cols,show='headings'); tree.grid(row=0,column=0,sticky='nsew'); sy=ttk.Scrollbar(frame,orient='vertical',command=tree.yview); sy.grid(row=0,column=1,sticky='ns'); sx=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview); sx.grid(row=1,column=0,sticky='ew'); tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set)
        for c,w in zip(cols,widths): tree.heading(c,text=c); tree.column(c,width=w,minwidth=50,anchor='center')
        return tree
    def render_criteria(self):
        for w in self.criteria.winfo_children(): w.destroy()
        self.label(self.criteria,'Rangos y criterios de evaluación',16,FG,True).pack(anchor='w',padx=15,pady=(14,8))
        for n,sp in self.specs.items(): self.label(self.criteria,f'{n}: {range_text(sp)}   |   {sp["source"]}',10).pack(anchor='w',padx=15,pady=5)
        self.label(self.criteria,'LEYENDA',11,BLUE,True).pack(anchor='w',padx=15,pady=(14,5))
        for st,c in COLORS.items(): self.label(self.criteria,'●  '+st,10,c,True).pack(anchor='w',padx=15,pady=3)
        self.label(self.criteria,'Precaución: dentro del 10 % próximo a un límite. Los umbrales de turbidez y TDS son solo operativos de ejemplo.',9,MUTED,wraplength=700,justify='left').pack(anchor='w',padx=15,pady=8)
        self.label(self.criteria,'D.S. 004-2017-MINAM, categoría 3 D1. Temperatura: Δ3 °C respecto del promedio mensual multianual del área; configura la referencia local.\nLa supervisión parcial no certifica la aptitud integral del agua.',9,MUTED,justify='left',wraplength=700).pack(anchor='w',padx=15)
    def toggle_connection(self):
        if self.online:
            self.disconnect(); return
        try:
            host=str(ipaddress.IPv4Address(self.host.get().strip())); port=int(self.port.get()); unit=int(self.unit.get())
            if not 1<=port<=65535 or not 0<=unit<=255: raise ValueError()
        except ValueError:
            messagebox.showerror('Conexión','Introduce una IPv4, puerto 1–65535 y Unit ID 0–255.'); return
        endpoint=(host,port,unit)
        if self.rows and endpoint!=self.record_endpoint:
            messagebox.showwarning('Conexión','Exporta y reinicia el registro antes de cambiar de equipo.'); return
        self.endpoint=endpoint; self.session+=1; self.online=True; self.connected_ok=False
        for e in (self.ip_entry,self.port_entry,self.unit_entry): e.config(state='disabled')
        self.connect_button.config(text='Desconectar ESP32'); self.connlabel.config(text='CONECTANDO…',fg='#facc15'); self.poll()
    def disconnect(self):
        self.online=False; self.session+=1; self.connected_ok=False; self.pause()
        if self.poll_job is not None: self.after_cancel(self.poll_job); self.poll_job=None
        self.latest=None; self.update_cards(); self.connect_button.config(text='Conectar ESP32'); self.connlabel.config(text='DESCONECTADO',fg=MUTED)
        for e in (self.ip_entry,self.port_entry,self.unit_entry): e.config(state='normal')
    def poll(self):
        self.poll_job=None
        if not self.online: return
        if self.pending:
            self.poll_job=self.after(100,self.poll); return
        self.pending=True; session=self.session; record=self.record_session; endpoint=self.endpoint
        def work():
            try: self.results.put((session,record,leer(*endpoint),None))
            except Exception as exc: self.results.put((session,record,None,str(exc)))
        Thread(target=work,daemon=True).start()
    def process_results(self):
        try:
            while True:
                session,record,values,error=self.results.get_nowait(); self.pending=False
                if session!=self.session or not self.online: continue
                if error is not None:
                    if self.connected_ok: self.evento_red('SIN DATOS')
                    self.connected_ok=False; self.latest=None; self.connlabel.config(text='SIN COMUNICACIÓN — reintentando',fg='#fb7185'); self.runlabel.config(text='Sin datos: '+error[:90],fg='#fb7185',wraplength=220)
                    self.update_cards()
                else:
                    if not self.connected_ok: self.evento_red('NORMAL')
                    self.connected_ok=True; self.latest=values
                    valid=sum(v is not None for v in values.values()); self.connlabel.config(text=f'WIFI OK • {valid}/5 sensores',fg='#4ade80' if valid else '#facc15'); self.update_cards()
                    if self.running and record==self.record_session:
                        if valid: self.append_reading(values)
                        else: self.runlabel.config(text='Esperando sensores válidos',fg='#facc15')
                    elif self.running: self.runlabel.config(text='Esperando nueva lectura',fg=MUTED)
                    elif self.runlabel.cget('text').startswith('Sin datos:'): self.runlabel.config(text='Conexión recuperada',fg=MUTED)
                self.poll_job=self.after(int(self.interval.get()),self.poll)
        except Empty: pass
        self.after(50,self.process_results)
    def evento_red(self,estado):
        if not self.running: return
        stamp=datetime.now().strftime('%H:%M:%S'); self.alarmtree.insert('', 'end',values=[stamp,len(self.rows),'Comunicación','—',estado],tags=(estado,))
    def update_cards(self):
        for n,sp in self.specs.items():
            v=self.latest.get(n) if self.latest is not None else None; st=status(v,sp)
            self.values[n].config(text='—' if v is None else f'{v:.{sp["digits"]}f}'); self.states[n].config(text=st,fg=COLORS[st]); self.ranges[n].config(text=range_text(sp))
    def start(self):
        if self.running: return
        if not self.online: messagebox.showinfo('Adquisición','Conecta primero el ESP32.'); return
        try:
            limit=int(self.quantity.get()); ms=int(self.interval.get()); assert 100<=limit<=1000 and ms>=100
        except (ValueError,AssertionError): messagebox.showerror('Adquisición','Cantidad válida: 100 a 1000.'); return
        if len(self.rows)>=limit: messagebox.showinfo('Registro','Registro completo. Reinicia o aumenta la cantidad.'); return
        self.limit=limit; self.ms=ms; self.running=True; self.record_session+=1; self.started=monotonic(); self.record_endpoint=self.endpoint; self.runlabel.config(text='Esperando lecturas reales',fg='#4ade80'); self.refresh()
    def append_reading(self,values):
        i=len(self.rows); t=round(self.elapsed+monotonic()-self.started,3); r=dict(values,id=i+1,t=t,fecha=datetime.now(),endpoint=f'{self.endpoint[0]}:{self.endpoint[1]} / ID {self.endpoint[2]}'); self.rows.append(r)
        stamp=r['fecha'].strftime('%H:%M:%S.%f')[:-3]
        self.hist.insert('', 'end', values=[i+1,stamp,f'{t:.2f}']+['—' if r[n] is None else f'{r[n]:.{self.specs[n]["digits"]}f}' for n in NAMES]); self.hist.yview_moveto(1)
        for n in NAMES:
            sp=self.specs[n]; st=status(r[n],sp); prev=self.previous.get(n)
            if st!=prev and (st!='NORMAL' or prev is not None):
                self.alarmtree.insert('', 'end', values=[stamp,i+1,n,'—' if r[n] is None else f'{r[n]:g} {sp["unit"]}',st],tags=(st,)); self.alarmtree.yview_moveto(1)
            self.previous[n]=st
        self.runlabel.config(text='Adquiriendo datos por WiFi',fg='#4ade80'); self.refresh()
        if len(self.rows)>=self.limit: self.pause(); self.runlabel.config(text='Registro completo',fg='#4ade80')
    def pause(self):
        if self.running: self.elapsed+=monotonic()-self.started; self.record_session+=1
        self.running=False; self.runlabel.config(text='Registro pausado',fg='#facc15')
    def reset(self):
        if self.rows and not messagebox.askyesno('Reiniciar','¿Borrar el registro actual? Exporta primero si lo necesitas.'): return
        self.pause(); self.rows.clear(); self.previous.clear(); self.elapsed=0; self.record_endpoint=None
        for tree in (self.hist,self.alarmtree): tree.delete(*tree.get_children())
        self.runlabel.config(text='En espera',fg=MUTED); self.refresh()
    def refresh(self):
        self.update_cards()
        self.progress.configure(maximum=self.limit,value=len(self.rows)); self.count.config(text=f'{len(self.rows)} / {self.limit} lecturas'); self.draw()
    def draw(self):
        self.figure.clear(); names=NAMES if self.variable.get()=='Todas' else [self.variable.get()]; rows=self.rows[-int(self.window.get()):]; x=[r['t'] for r in rows]
        axes=self.figure.subplots(len(names),1,squeeze=False,sharex=True).ravel()
        for ax,n in zip(axes,names):
            sp=self.specs[n]; y=[r[n] if r[n] is not None else math.nan for r in rows]; ax.set_facecolor('#0e1c2e'); ax.tick_params(colors=MUTED,labelsize=8); ax.grid(True,color=BORDER,alpha=.65); ax.set_ylabel(sp['unit'],color=MUTED,fontsize=8); ax.set_title(n,color=FG,fontsize=10,loc='left',pad=3)
            for s in ax.spines.values(): s.set_color(BORDER)
            if self.graph.get()=='Barras': ax.bar(x,y,width=max(.01,self.ms/1000*.7),color=sp['color'],alpha=.8)
            elif self.graph.get()=='Puntos': ax.scatter(x,y,color=sp['color'],s=15)
            else: ax.plot(x,y,color=sp['color'],linewidth=1.7,marker='o' if len(x)<2 else None)
            for lim in (sp['low'],sp['high']):
                if lim is not None: ax.axhline(lim,color='#fb7185',ls='--',lw=1,alpha=.85)
            if not rows: ax.text(.5,.5,'Conecta el ESP32 e inicia la adquisición',transform=ax.transAxes,ha='center',va='center',color=MUTED,fontsize=9)
        axes[-1].set_xlabel('Tiempo de adquisición (s)',color=MUTED,fontsize=9); self.figure.subplots_adjust(left=.11,right=.97,top=.94,bottom=.13,hspace=.65 if len(names)>1 else .3); self.canvas.draw_idle()
    def save(self):
        if not self.rows: messagebox.showinfo('Excel','Primero registra lecturas.'); return
        p=filedialog.asksaveasfilename(defaultextension='.xlsx',filetypes=[('Excel','*.xlsx')],initialfile='AQUA_SCADA_WIFI_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.xlsx')
        if not p: return
        try: exportar(p,list(self.rows),self.specs)
        except Exception as e: messagebox.showerror('Excel',str(e)); return
        messagebox.showinfo('Excel',f'Se guardaron {len(self.rows)} lecturas y estadísticas.\n{p}')
    def settings(self):
        w=tk.Toplevel(self); w.title('Criterios operativos'); w.configure(bg=PANEL); w.transient(self); w.grab_set(); w.resizable(False,False)
        self.label(w,'Configurar referencia y límites operativos',14,FG,True).grid(row=0,column=0,columnspan=2,padx=14,pady=12)
        entries=[]
        for i,(label,val) in enumerate([('Temperatura de referencia (°C)',self.specs['Temperatura']['low']+3),('Turbidez máxima (NTU)',self.specs['Turbidez']['high']),('TDS máximo (mg/L)',self.specs['TDS']['high'])],1):
            self.label(w,label).grid(row=i,column=0,sticky='w',padx=14,pady=5); v=tk.StringVar(value=str(val)); self.entry(w,v).grid(row=i,column=1,padx=14,pady=5,ipady=4); entries.append(v)
        self.label(w,'pH y EC conservan los límites ECA D1.\nLos límites operativos no son normativos.',9,MUTED,justify='left').grid(row=4,column=0,columnspan=2,pady=8)
        def apply():
            import math
            try:
                ref,turb,tds=[float(v.get()) for v in entries]; assert all(map(math.isfinite,[ref,turb,tds])) and 0<=ref<=100 and turb>0 and tds>0
            except (ValueError,AssertionError): messagebox.showerror('Criterios','Introduce valores finitos y válidos.',parent=w); return
            if self.rows or self.running:
                messagebox.showwarning('Criterios','Reinicia el registro antes de cambiar límites para mantener coherencia de las alarmas.',parent=w); return
            self.specs['Temperatura'].update(low=ref-3,high=ref+3,source=f'ECA D1: Δ3 °C; referencia configurada {ref:g} °C'); self.specs['Turbidez']['high']=turb; self.specs['TDS']['high']=tds; self.render_criteria(); self.refresh(); w.destroy()
        self.button(w,'Aplicar',apply,'#075985').grid(row=5,column=0,columnspan=2,pady=12)
    def close(self):
        if self.rows and not messagebox.askyesno('Salir','¿Cerrar la aplicación? Las lecturas no exportadas se perderán.'): return
        self.disconnect(); self.destroy()

if __name__=='__main__': AquaScada().mainloop()
