
#importamos todas las librerias que se usaran
from imagenes import *
import sys
from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtWidgets import QApplication, QMainWindow, QLCDNumber
from PyQt5.QtCore import Qt, QTime, QTimer
from datetime import datetime
from PyQt5.QtGui import QPixmap
from PyQt5.uic import loadUi
import time
from time import sleep
import qrcode
import RPi.GPIO as GPIO
import gc
import joblib
import numpy as np
from sklearn.preprocessing import normalize
from PyQt5.QtCore import*

#Base de datos y vision
import tflite_runtime.interpreter as tflite
import json
import hashlib  
import sqlite3



#libreria para generar excel
import openpyxl

#librerias espectometro
import as7265x
import smbus
import numpy as np
import warnings

warnings.filterwarnings('ignore')

loaded_model = joblib.load('/home/pi/Desktop/hmi_final_v10/modeloa.pkl')


#crear archivo para guardar valores pet
workbook=openpyxl.Workbook()
#crear hoja
sheet=workbook.create_sheet(title='valoressensor')


#declaramos gpio
GPIO.setmode(GPIO.BOARD)

GPIO.setwarnings(False)


#definimos entradas y salidas raspberry
#entradas:
s1 = 29 #sensor inicial presencia (presencia 1) (al detectar objeto manda 0)
s2 = 21 #sensor final presencia (presencia 2)  (al detectar objeto manda 1)

s4 = 23 #humedad y temperatura proveniente de arduino
s5 = 24 #sensor de peso proveniente de arduino

s6 = 37 #Sensor de latas (RVM añadido)
s7 = 33 #Sensor de tapas (RVM añadido)

#Servo de mariposa CONIGURACION (RVA añadido)
servo_pin = 22
#GPIO.setmode(GPIO.BCM)
GPIO.setup(servo_pin, GPIO.OUT)
servo_pwm = GPIO.PWM(servo_pin, 50)

#usando sensores de nivel
#set GPIO Pins
GPIO_TRIGGER_PET = 16
GPIO_ECHO_PET = 18 #peligroso, conectar con resistencias
GPIO_TRIGGER_Al = 13 #(RVM Añadido)
GPIO_ECHO_Al = 15 #peligroso, conectar con resistencias (RVM Añadido)

#set GPIO direction (IN / OUT)
GPIO.setup(GPIO_TRIGGER_PET, GPIO.OUT)
GPIO.setup(GPIO_ECHO_PET, GPIO.IN)
GPIO.setup(GPIO_TRIGGER_Al, GPIO.OUT) #(RVM Añadido)
GPIO.setup(GPIO_ECHO_Al, GPIO.IN) #(RVM Añadido)


#salidas
in3 = 38
in4 = 40
enb = 36

#definimos los pines como entradas o salidas
GPIO.setup(s1,GPIO.IN)
GPIO.setup(s2,GPIO.IN)

GPIO.setup(s4,GPIO.IN)
GPIO.setup(s5,GPIO.IN)

GPIO.setup(in3,GPIO.OUT)
GPIO.setup(in4,GPIO.OUT)
GPIO.setup(enb,GPIO.OUT)

GPIO.setup(s6,GPIO.IN) #SENSOR DE LATAS
GPIO.setup(s7,GPIO.IN) #SENSOR DE TAPAS

#declaramos condiciones iniciales
GPIO.output(in3,GPIO.LOW)
GPIO.output(in4,GPIO.LOW)
p=GPIO.PWM(enb,100)

p.start(25)





#--------------------------aqui inician las clases------------------------------


#Clase fondo
class fondo(QMainWindow):
    data=[]
    nbotellas=0
    def __init__(self, parent=None):
        super(fondo, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/procesando.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.label.setText("Cargando...")
        self.procesandopet.setValue(99)

############################################CLASE PRINCIPAL ##############################

class principal(QMainWindow):
    contadorusuario = 0
    contadordia = 0
    contadormes = 0
    contadorhora = 0
    saldo_actual = 0 #aculuacion de saldo (RVM añadido)
    horaactual = datetime.now().time().hour
    diaactual = datetime.now().day
    mesactual = datetime.now().month
    timer=QTimer()
    seguirmostrando=0
    
    def __init__(self, parent=None):
        principal.a = 0
        super(principal, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/menuv1.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        #instrucciones para que no genere memoria
        self.info_window = None  # Nueva instancia de info almacenada como atributo
        self.usuario_window = None  # Nueva instancia de usuario donde se almacena como atributo (RVM añadido)
      
        #atributos de botones
        self.ajustes.clicked.connect(self.f_info)
        self.estadisticas.clicked.connect(self.f_estadisticas)
        self.iniciar.clicked.connect(self.f_identificacion)
        
        #instruccion que reinicia el contador de usuario
        principal.contadorusuario=0
        principal.idUsuario=0
        
        #instruccion que reinicia el nivel lleno de almacenamiento para ventana agregar pet
            
        
        principal.timer.timeout.connect(self.lcd_number)
        principal.timer.start(1000)
      
        #instruccion que manda a traer al la funcion de medir de PET y Aluminio
        principal.timer.timeout.connect(self.medir_PET)
        principal.timer.timeout.connect(self.medir_Aluminio) #(RVM añadido)
        
        #instrucciom que manda a traer al sensor de obstaculos, temperatura y humedad
        principal.timer.timeout.connect(self.condiciones)
        
        
    #funcion que evalua las condiciones iniciales 
    def condiciones(self):
       #deteccion de obstrucciones y/o temperatura y humedad
        if((GPIO.input(s2)==1) or (GPIO.input(s4) == 1) or (GPIO.input(s1)==0)):
            self.nivelalmacenamiento.hide()
            self.nivelalmacenamiento_2.hide() #Barra de sensor Aluminio (RVM añadido)
            self.iniciar.hide()
            self.ajustes.hide()
            self.estadisticas.hide()
            self.etiquetallenado.hide()
            self.etiquetallenado_2.hide()
            self.etiquetallenado_3.hide()
            self.etiquetallenado_4.hide() #Texto de sensor Aluminio (RVM añadido)
            self.notificacion.setGeometry(190,140,650,401)
            if ((GPIO.input(s2))== 1 or (GPIO.input(s1))== 0):
              self.notificacion.setText("Obstrucción en la banda detectada\n para poder continuar retire \nel residuo cuidadosamente, si\n los problemas persisten\n acuda con alumnos consejeros.")
          
            if GPIO.input(s4) == 1:
              self.notificacion.setText("Exceso de Temperatura y/o Humedad \ndetectadas, espere hasta que las \ncondiciones ambientales mejoren,\nsi el problema persiste acuda\n con los alumnos\n consejeros. ")
        else:
            self.notificacion.setText(" ")
            self.notificacion.setGeometry(270,450,511,121)
            self.nivelalmacenamiento.show()
            self.nivelalmacenamiento_2.show() #(RVM añadido)
            if(principal.dist)<principal.distancia_lleno: #Checar almacenamiento PET (RVM añadido)
              self.iniciar.hide()
              self.notificacion.setText("¡ALMACENAMIENTO PET LLENO! Revisa en información como vaciar el almacenamiento") # modificacion
            #----------------------------------#
            if(principal.dist_Al)<principal.distancia_lleno_Al: #Checar almacenamiento Aluminio (RVM añadido)
              self.iniciar.hide()
              self.notificacion.setText("¡ALMACENAMIENTO ALUMINIO LLENO! Revisa en información como vaciar el almacenamiento") #modificacion
            #-----------------------------------#
            if(GPIO.input(s7))== 0: #Checar almacenamiento Tapas (RVM añadido)
              self.iniciar.hide()
              self.notificacion.setText("¡ALMACENAMIENTO DE TAPAS LLENO! Revisa en información como vaciar el almacenamiento") #modificacion
            #-----------------------------------#
            else:
                self.iniciar.show()
            self.ajustes.show()
            self.estadisticas.show()
            self.etiquetallenado.show()
            self.etiquetallenado_2.show()
            self.etiquetallenado_3.show()
            self.etiquetallenado_4.show() #(RVM añadido)
            
            
    
    #funcion encargada de medir el almacenamiento de PET
    def medir_PET(self):
     
        # Sensor para detectar nivel de almacenamiento
        #Se manda a traer la funcion
        principal.dist = principal.distance_PET(self) #x modificacion (RVM añadido)
        #interpolacion lineal
        principal.distancia_vacio=78 #x1  100%=y1
        principal.distancia_lleno=18 #x2 0%=y2
        
        #interpolacionlineal= y=y1+((y2-y1)/(x2-x1))*(x-x1)
        nivel=(100+((0-100)/(18-78))*(principal.dist-75))
         
         
        #declaramos valores de llenado y vacio
        if(principal.dist)>principal.distancia_vacio :
            #"Nivel de llenado = 0%"
            self.iniciar.show()
            self.notificacion.setText(" ")
            self.nivelalmacenamiento.setValue(0)
            
        elif(principal.dist)<principal.distancia_lleno :
            #"Nivel de llenado = 100%"
            self.notificacion.setText("¡ALMACENAMIENTO PET LLENO! Revisa en información como vaciar el almacenamiento") #modificacion (RVM añadido)
              
            self.nivelalmacenamiento.setValue(100)
            self.iniciar.hide()
        
        else:
            #nivel actual
            niveldisponible=100-nivel
            self.iniciar.show()
            self.nivelalmacenamiento.setValue(int(niveldisponible))
            if(niveldisponible)>70:
              self.notificacion.setText("Nivel casi lleno")
            else:
              self.notificacion.setText(" ")
          
    #Funcion modificada (RVM añadido)
    #Proceso para sensor de nivel de PET#
    def distance_PET(self):
        # set Trigger to HIGH
       GPIO.output(GPIO_TRIGGER_PET, True)

       # set Trigger after 0.01ms to LOW
       time.sleep(0.00001)
       GPIO.output(GPIO_TRIGGER_PET, False)

       StartTime = time.time()
       StopTime = time.time()

       # save StartTime
       while GPIO.input(GPIO_ECHO_PET) == 0:
            StartTime = time.time()

       # save time of arrival
       while GPIO.input(GPIO_ECHO_PET) == 1:
            StopTime = time.time()

            # time difference between start and arrival
            TimeElapsed_PET = StopTime - StartTime
            # multiply with the sonic speed (34300 cm/s)
            # and divide by 2, because there and back
            distance_PET = (TimeElapsed_PET * 34300) / 2

       return distance_PET

#----------------------------------------------------------------# (RVM añadido)
    #funcion encargada de medir el almacenamiento de Aluminio
    def medir_Aluminio(self):
     
        # Sensor para detectar nivel de almacenamiento
        #Se manda a traer la funcion
        principal.dist_Al = principal.distance_Al(self) #x
        #interpolacion lineal
        principal.distancia_vacio_Al=78 #x1  100%=y1
        principal.distancia_lleno_Al=18 #x2 0%=y2
        
        #interpolacionlineal= y=y1+((y2-y1)/(x2-x1))*(x-x1)
        nivel_Al=(100+((0-100)/(18-78))*(principal.dist_Al-75))
         
         
        #declaramos valores de llenado y vacio
        if(principal.dist_Al)>principal.distancia_vacio_Al :
            #"Nivel de llenado = 0%"
            self.iniciar.show()
            self.notificacion.setText(" ")
            self.nivelalmacenamiento_2.setValue(0)
            
        elif(principal.dist_Al)<principal.distancia_lleno_Al :
            #"Nivel de llenado = 100%"
            self.notificacion.setText("¡ALMACENAMIENTO ALUMINIO LLENO! Revisa en información como vaciar el almacenamiento") #modificacion (RVM añadido)
              
            self.nivelalmacenamiento_2.setValue(100)
            self.iniciar.hide()
        
        else:
            #nivel actual
            niveldisponible_Al=100-nivel_Al
            self.iniciar.show()
            self.nivelalmacenamiento_2.setValue(int(niveldisponible_Al))
            if(niveldisponible_Al)>70:
              self.notificacion.setText("Nivel casi lleno")
            else:
              self.notificacion.setText(" ")
          

    #Proceso para sensor de nivel de Aluminio#
    def distance_Al(self):
        # set Trigger to HIGH
       GPIO.output(GPIO_TRIGGER_Al, True)

       # set Trigger after 0.01ms to LOW
       time.sleep(0.00001)
       GPIO.output(GPIO_TRIGGER_Al, False)

       StartTime_2 = time.time()
       StopTime_2 = time.time()

       # save StartTime
       while GPIO.input(GPIO_ECHO_Al) == 0:
            StartTime_2 = time.time()

       # save time of arrival
       while GPIO.input(GPIO_ECHO_Al) == 1:
            StopTime_2 = time.time()

            # time difference between start and arrival
            TimeElapsed_Al = StopTime_2 - StartTime_2
            # multiply with the sonic speed (34300 cm/s)
            # and divide by 2, because there and back
            distance_Al = (TimeElapsed_Al * 34300) / 2

       return distance_Al
#------------------------------------------------------# (RVM añadido)

    def contadoru(self):
        principal.contadorusuario = principal.contadorusuario + 1
        principal.contadordia = principal.contadordia + 1
        principal.contadorhora = principal.contadorhora + 1
        principal.contadormes = principal.contadormes + 1

   
   
   #--------------Funciones para cambiar de ventana
   
   
    def f_info(self):
        if not self.info_window:
            self.info_window = info(self)
        self.info_window.show()
        self.hide()
        

    def f_estadisticas(self):
        estadisticas_ventana.show()
        
        estadisticas_ventana.actualizarvalores()
        self.close()

    #funcion de validacion de usuario (RVM añadido)-----------------------
    def f_identificacion(self):
        if not self.usuario_window:
            self.usuario_window = Consulta(self)
        self.usuario_window.show()
        self.hide()
    

    def lcd_number(self):
        hora_actual = datetime.now().time()
        fecha_actual = datetime.now()

        horanuevo = hora_actual.hour
        dianuevo = fecha_actual.day
        mesnuevo = fecha_actual.month

        if dianuevo == principal.diaactual:
            pass
        else:
            principal.contadordia = 0
            principal.diaactual = fecha_actual.day

        if horanuevo == principal.horaactual:
            pass
        else:
            principal.contadorhora = 0
            principal.horaactual = hora_actual.hour

        if mesnuevo == principal.mesactual:
            pass
        else:
            principal.contadormes = 0
            principal.mesactual = fecha_actual.month

        time = datetime.now()
        fechas = time.strftime("%d-%m-%Y")
        self.fecha.setSegmentStyle(QLCDNumber.Flat)
        self.fecha.setDigitCount(10)
        self.fecha.display(fechas)

        hora = time.strftime("%H:%M:%S")
        self.Hora.setSegmentStyle(QLCDNumber.Flat)
        self.Hora.setDigitCount(10)
        self.Hora.display(hora)

##(RVM añadido)-----------------------------------------------------
#Clase para consultar con la base de datos
class Consulta(QMainWindow):

    def __init__(self, parent=None, *args):
        super(Consulta, self).__init__(parent=parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/identificacion.ui', self)

        #Configuracion de ventana
        #self.setWindowTitle("Mi app")
        #self.setFixedSize(1000, 600)
        self.setWindowFlag(Qt.FramelessWindowHint) #Eliminar barra de titulo

        # Variable para almacenar el campo activo
        self.campo_activo = None

        # Asignar evento de focus a los QLineEdit
        self.id.installEventFilter(self)
        self.password.installEventFilter(self)

        #Configuracion de botones
        self.uno.clicked.connect(lambda: self.digito("1"))
        self.dos.clicked.connect(lambda: self.digito("2"))
        self.tres.clicked.connect(lambda: self.digito("3"))
        self.cuatro.clicked.connect(lambda: self.digito("4"))
        self.cinco.clicked.connect(lambda: self.digito("5"))
        self.seis.clicked.connect(lambda: self.digito("6"))
        self.siete.clicked.connect(lambda: self.digito("7"))
        self.ocho.clicked.connect(lambda: self.digito("8"))
        self.nueve.clicked.connect(lambda: self.digito("9"))
        self.cero.clicked.connect(lambda: self.digito("0"))
        self.borrar.clicked.connect(lambda: self.digito("borrar"))
        self.regresar.clicked.connect(self.volver)
        self.regresar.show()
        self.aceptar.clicked.connect(self.validarUsuario)

        #Base de datos
        self.conn = sqlite3.connect('BaseDatos/RVM_DB.db') #Hacer coneccion con la base de datos
        self.c = self.conn.cursor() #establecer cursor

    # Evento para detectar qué QLineEdit fue seleccionado
    def eventFilter(self, obj, event):
        if event.type() == QEvent.FocusIn:
            self.campo_activo = obj  # Guarda el campo activo
        return super().eventFilter(obj, event)

    #funcion para presionar digitos
    def digito(self,pressed):
        if self.campo_activo:  # Si hay un campo seleccionado   
            if pressed == "borrar":
                self.campo_activo.setText("")
            else:
                self.campo_activo.setText(f'{self.campo_activo.text()}{pressed}')

    def validarUsuario(self):
        usuario = self.id.text()
        passwordDB = hashlib.sha512(self.password.text().encode()) #encriptar contraseña por hashlib
        
        #print(password.hexdigest()) #Ver el objeto hash pero no esta desencriptado
        self.c.execute('SELECT * FROM usuarios WHERE id = ? AND password = ?',(usuario,passwordDB.hexdigest()))
        validacion = self.c.fetchone() #obtener el resultado de la consulta
        
        if validacion:
            self.respuesta.setText("Usuario valido.")
            self.respuesta.setStyleSheet("background: green; color:white")
            
            #Guardar ID de usuario
            principal.idUsuario = int(usuario)
            principal.saldo_actual = 0
            principal.contadordia = 0

            self.begin()
            time.sleep(1)
        else:
            self.respuesta.setText("Usuario o contraseña no validos.")
            self.respuesta.setStyleSheet("background: tomato; color:white")
    
    #FUNCION para iniciar reciclaje
    def begin(self):
        ingresopet_ventana.show()
        self.close()
    
    
    #funcion volver
    def volver(self):
      self.close()
      self.parent().show()

##(RVM añadido)-----------------------------------------------------

class info(QMainWindow):
    def __init__(self, parent=None):
        super(info, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/info.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.regresar.clicked.connect(self.back)
        self.salir.clicked.connect(self.cerrar)
        self.salir_window = None  # Nueva instancia de salir almacenada como atributo
        
        

    #funcion regresar
    def back(self):
        self.close()
        self.parent().show()
        
    #funcion cerrar
    def cerrar(self):
        if not self.salir_window:
            self.salir_window = salir(self)
        self.salir_window.show()
        self.hide()
        
        
#clase salir
class salir(QMainWindow):
    def __init__(self, parent=None):
        super(salir, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/salir.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.uno.clicked.connect(lambda: self.digito("1"))
        self.dos.clicked.connect(lambda: self.digito("2"))
        self.tres.clicked.connect(lambda: self.digito("3"))
        self.cuatro.clicked.connect(lambda: self.digito("4"))
        self.cinco.clicked.connect(lambda: self.digito("5"))
        self.seis.clicked.connect(lambda: self.digito("6"))
        self.siete.clicked.connect(lambda: self.digito("7"))
        self.ocho.clicked.connect(lambda: self.digito("8"))
        self.nueve.clicked.connect(lambda: self.digito("9"))
        self.cero.clicked.connect(lambda: self.digito("0"))
        self.borrar.clicked.connect(lambda: self.digito("borrar"))
        self.regresar.clicked.connect(self.volver)
        self.finalizar.clicked.connect(self.cerrarp)
        
    #funcion para presionar digitos
    def digito(self,pressed):
      if pressed == "borrar":
        self.password.setText("")
      else:
        self.password.setText(f'{self.password.text()}{pressed}')
    
    #funcion volver
    def volver(self):
      self.close()
      self.parent().show()

    #funcion para salir de la hmi
    def cerrarp(self):
      if self.password.text() == "2018":
        
        sys.exit()
      else:
        self.respuesta.setText("Contraseña\nincorrecta")




class estadisticas(QMainWindow):
    def __init__(self, parent=None):
        super(estadisticas, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/estadisticas.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.regresar.clicked.connect(self.back)
        self.botellasdia.setMode(QLCDNumber.Dec)
        self.botellasdia.display(principal.contadordia)
        self.botellashora.setMode(QLCDNumber.Dec)
        self.botellashora.display(principal.contadorhora)
        self.botellames.setMode(QLCDNumber.Dec)
        self.botellames.display(principal.contadormes)
    
    def actualizarvalores(self):
        
        # == Extraer informacion de la base de datos == # (RVM añadido)
        conn = sqlite3.connect("/home/pi/Desktop/hmi_final_v10/BaseDatos/RVM_DB.db")
        cursor = conn.cursor()
        cursor.execute("SELECT saldo FROM usuarios WHERE id = ?", (principal.idUsuario,))
        resultado = cursor.fetchone()
        conn.close()
        
        #Actualizar estadisticas
        self.botellasdia.display(principal.saldo_actual)
        self.botellashora.display(principal.contadordia)
        
        if resultado:
            saldo_total = resultado[0]
            self.botellames.display(saldo_total)
        
        
    def back(self):
        principal_ventana.show()
        self.close()
      
      
      
      
      
#clase ingresopet
class ingresopet(QMainWindow):
    
    huboresiduo=0# instruccion que evalua si en el proceso se detecto botella
        
    def __init__(self, parent=None):
        super(ingresopet, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/ingresopet_2.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.regresar.clicked.connect(self.back)
        self.continuar.clicked.connect(self.cont)
        self.continuar.show()
        self.label_2.hide()
        
        principal.timer.timeout.connect(self.objeto)
        
        
        
    def objeto(self):
      #declaramos valores de hay residuo o no
      if(GPIO.input(s1))== 0 :
          self.continuar.show()
          self.label_2.show()
          
      else:
          self.continuar.hide()
          self.label_2.hide()
          
        
    #funcion que se encarga de avanzar si se detecto botella 
    def cont(self):
        
      #si detecto botella avanzare hasta que la botella sea detectada por el sensor de enmedio
        if ((GPIO.input(s1))== 0 and (GPIO.input(s2))== 0):
          while (GPIO.input(s2))== 0:
            GPIO.output(in3,GPIO.HIGH)
            GPIO.output(in4,GPIO.LOW)
            
          GPIO.output(in3,GPIO.LOW)
          GPIO.output(in4,GPIO.HIGH)
          sleep(0.27)
          GPIO.output(in3,GPIO.LOW)
          GPIO.output(in4,GPIO.LOW)
          ingresopet.huboresiduo=1
          

        self.close()
        cargando_ventana.show()
        cargando_ventana.cronometro()
        
        
    
    #funcion atras
    def back(self):
        #instruccion que devuelve el residuo si es que hay, cuando el usuario ingresa una botella y se regresa al menu principal
         
        if GPIO.input(s1)==0:
          for i in range(3):
            GPIO.output(in3,GPIO.LOW)
            GPIO.output(in4,GPIO.HIGH)
            sleep(1)
        GPIO.output(in3,GPIO.LOW)
        GPIO.output(in4,GPIO.LOW)
        
        principal_ventana.show()
        self.close()
        
        
        
##########################################clase encargada de evaluar si es pet/lata o no##############################
#clase cargando  
class cargando(QMainWindow):
    quees=0
    
    def __init__(self, parent=None):
        super(cargando, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/procesando.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.label.setText("Procesando...")

        
    def cronometro(self):
        self.procesandopet.setValue(1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.progreso)
        self.timer.start(1000)
    
    def progreso(self):
        #contador de botellas
        
        fondo.nbotellas=fondo.nbotellas+1
        
        #evaluacion es pet o no
        #condiciones para ser aceptado
        i2c = smbus.SMBus(1)
        sensor = as7265x.AS7265X(i2c)

        sensor.begin()
        sensor.enableBulb(as7265x.LED_WHITE)
        sensor.setBulbCurrent(as7265x.LED_CURRENT_LIMIT_50MA, as7265x.LED_IR);
        sensor.enableBulb(as7265x.LED_IR)
        sensor.enableBulb(as7265x.LED_UV)
        sensor.setIntegrationCycles(10)#10

        '''Alphabetical order is not spectral order. ie
        A,B,C,D,E,F,G,H,I,J,K,L,R,S,T,U,V,W .
        According to the data sheets, the spectral order is
        A,B,C,D,E,F,G,H,R,I,S,J,T,U,V,W,K,L.

        The order in the example reflects the UV to NIR spectral order.
        '''
        
        sensor.takeMeasurements()
        a=sensor.getCalibratedA()#410nm
        b=sensor.getCalibratedB()#435nm
        c=sensor.getCalibratedC()#460nm
        d=sensor.getCalibratedD()#485nm
        e=sensor.getCalibratedE()#510nm
        f=sensor.getCalibratedF()#535nm
        g=sensor.getCalibratedG()#560nm
        h=sensor.getCalibratedH()#585nm
        r=sensor.getCalibratedR()#610nm
        i=sensor.getCalibratedI()#645nm
        s=sensor.getCalibratedS()#680nm
        j=sensor.getCalibratedJ()#705nm
        t=sensor.getCalibratedT()#730nm
        u=sensor.getCalibratedU()#760nm
        v=sensor.getCalibratedV()#810nm
        w=sensor.getCalibratedW()#860nm
        k=sensor.getCalibratedK()#900nm
        l=sensor.getCalibratedL()#940nm
    
    

        #informacion por agregar
        fondo.data= ["Botella"+ str(fondo.nbotellas),str(a),str(b),str(c),str(d),str(e),str(f),str(g),str(h),str(r),str(i),str(s),str(j),str(t),str(u),str(v),str(w),str(k),str(l)]
        sheet.append(fondo.data)

        #EVALUACION de si es pet o no

        espet=0
        
        #metodo nuevo
        datos_prueba = np.array([[a,b,c,d,e,f,g,h,r,i,s,j,t,u,v,w,k,l]])

        # Normalizar los datos de prueba
        datos_prueba_normalizados = normalize(datos_prueba, axis=1, norm='max')

        # Realizar predicciones con el modelo cargado
        predicciones = loaded_model.predict(datos_prueba_normalizados)


        # print("Prediccion:")
        # print(int(predicciones[0]))
        # print(type(int(predicciones[0])))
        if int(predicciones[0])==1:
          espet=1
          print("ES PET")
        else:
          espet=0
          print("NO ES PET")
        
        sensor.disableBulb(as7265x.LED_WHITE)
        sensor.disableBulb(as7265x.LED_IR)
        sensor.disableBulb(as7265x.LED_UV)
          
        #aqui se evalua sensor de presencia de residuo, posterior a ello se compara con sensor de pet para saber si es valido o no y posterior a ello se evalua si esta vacio o lleno con el sensor de peso
        if (((ingresopet.huboresiduo ==1) and (espet==1) and (GPIO.input(s5) == 0)) or
        ((ingresopet.huboresiduo ==1) and (GPIO.input(s6) == 1  ) and (GPIO.input(s5) == 0))):
          
        ##-------------Metodo de vision artifical y ren neuronal CNN para saber si es un modelo (RVM Añadido)----------------##  
        # === CONFIGURACIÓN PARA CLASIFICACIÓN DE MODELOS PET ===
            modelo_path = "/home/pi/Desktop/hmi_final_v10/VisionArtificial/modelo_CNN_botellas_latas.tflite"
            clases_json = "/home/pi/Desktop/hmi_final_v10/VisionArtificial/clases_entrenamiento.json"
            captura_path = "/home/pi/Desktop/hmi_final_v10/VisionArtificial/camara/captura.jpg"
            img_size = (128, 128)
            umbral_confianza = 0.55

            # === CAPTURAR IMAGEN NUEVA ===
            from picamera2 import Picamera2
            import cv2
            from PIL import Image
            #import numpy as np

            # Coordenadas de recorte (ajusta si cambias la posición física de la cámara)
            Y1, Y2 = 150, 450  # Altura
            X1, X2 = 300, 450  # Ancho

            picam2 = Picamera2()
            picam2.preview_configuration.main.size = (640, 480)
            picam2.preview_configuration.main.format = "RGB888"
            picam2.preview_configuration.align()
            picam2.configure("preview")
            picam2.start()
            sleep(2)
            picam2.set_controls({"AnalogueGain": 2.5})

            # Capturar imagen completa
            img = picam2.capture_array()
            picam2.close()

            # Recorte de imagen
            img_recortada = img[Y1:Y2, X1:X2]

            # Guardar imagen recortada
            cv2.imwrite(captura_path, img_recortada)


            # === CARGAR MODELO TFLITE ===
            modelo_valido = False #valor inicial
            
            with open(clases_json, "r") as f:
                class_names = json.load(f)

            image = Image.open(captura_path).resize(img_size)
            input_data = np.expand_dims(np.array(image, dtype=np.float32), axis=0)

            interpreter = tflite.Interpreter(model_path=modelo_path)
            interpreter.allocate_tensors()
            input_details = interpreter.get_input_details()
            output_details = interpreter.get_output_details()
            interpreter.set_tensor(input_details[0]['index'], input_data)
            interpreter.invoke()
            output_data = interpreter.get_tensor(output_details[0]['index'])[0]

            pred_idx = np.argmax(output_data)
            max_prob = np.max(output_data)

            if max_prob < umbral_confianza:
                print("🔴 Objeto no reconocido. No se asignan puntos.")
            else:
                final_label = class_names[pred_idx]
                prediccion = f"{final_label} ({max_prob*100:.1f}%)"
                print(f"🔍 Predicción: {prediccion}")

                # === ACTUALIZAR BASE DE DATOS ===
                db_path = "/home/pi/Desktop/hmi_final_v10/BaseDatos/RVM_DB.db"
                try:
                    conn = sqlite3.connect(db_path)
                    cursor = conn.cursor()

                    # Consultar puntuación desde la tabla ponderaciones
                    cursor.execute("SELECT puntos FROM ponderaciones WHERE clase = ?", (final_label,))
                    resultado = cursor.fetchone()

                    if resultado:
                        puntos = resultado[0]
                        modelo_valido = True
                        principal.saldo_actual += puntos
                        #cursor.execute("UPDATE usuarios SET saldo = saldo + ? WHERE id = ?", (puntos, principal.idUsuario))
                        #conn.commit()
                        
                    else:
                        print("⚠️ No se encontró ponderación para esta clase.")

                    # Mostrar saldo actualizado
                    print("\n Saldos de todos los usuarios:")
                    cursor.execute("SELECT id, saldo FROM usuarios")
                    todos = cursor.fetchall()
                    for user_id, saldo in todos:
                        print(f" - Usuario ID {user_id}: {saldo} puntos")

                except Exception as e:
                    print(f"⚠️ Error al actualizar base de datos: {e}")
                finally:
                    conn.close()

            #Funcion para mover mariposa (RVM añadido)
            def mover_servo(angulo):
                duty = 2.5 + (angulo / 18.0)
                servo_pwm.ChangeDutyCycle(duty)
                time.sleep(1.2)
                servo_pwm.ChangeDutyCycle(0)
            
            servo_pwm.start(0)
            mover_servo(115)
            time.sleep(1)
            
            #accion segun resultado del modelo
            if modelo_valido:
                
                servo_pwm.start(0)
                
                #Girar servo segun tipo
                if final_label.startswith("PET"):
                    mover_servo(65)
                elif final_label.startswith("LATA"):
                    mover_servo(155)
                else:
                    mover_servo(115)
                
                
                # #en caso de ser aceptada mover el motor por 3 segundos
                for i in range (115):
                    GPIO.output(in3,GPIO.HIGH)
                    GPIO.output(in4,GPIO.LOW)
                    sleep(0.035)
                    self.procesandopet.setValue(i)
                GPIO.output(in3,GPIO.LOW)
                GPIO.output(in4,GPIO.LOW)

                principal.contadoru(self)
                self.timer.timeout.disconnect(self.progreso)

                #aceptada_ventana.show()
                #self.close()
                mover_servo(115)
                time.sleep(0.5)
                mover_servo(115)
                #servo en horizonttal
                #servo_pwm.stop() #Detener PWM
                
                #Despliegue de ventana segun modelo
                if final_label.startswith("PET"):
                    aceptada_ventana.show()
                elif final_label.startswith("LATA"):
                    aceptada_ventana_lata.show()
                else:
                    print("Clase no clificada como PET o LATA")
                
                self.close()
                
            else:
                if ((GPIO.input(s5) == 1) and espet==1):
                    cargando.quees=1
                else: 
                    cargando.quees=0
                #se comprueba que exista algun residuo, en caso de que no, el sistema no movera la banda
                if ingresopet.huboresiduo==1:
                    for i in range(100):
                        GPIO.output(in3,GPIO.LOW)
                        GPIO.output(in4,GPIO.HIGH)
                        sleep(0.03)
                        self.procesandopet.setValue(i)

                GPIO.output(in3,GPIO.LOW)
                GPIO.output(in4,GPIO.LOW)

                self.timer.timeout.disconnect(self.progreso)

                rechazada_ventana.show()
                self.close()
                rechazada_ventana.f_quees()

                    

                
        ##-------------Metodo de vision artifical y ren neuronal CNN para saber si es un modelo (RVM Añadido)----------------## 


        #como no es aceptado debe regresarse      
        else:
          if ((GPIO.input(s5) == 1) and espet==1):
            cargando.quees=1
          else: 
            cargando.quees=0
          #se comprueba que exista algun residuo, en caso de que no, el sistema no movera la banda
          if ingresopet.huboresiduo==1:
            for i in range(100):
              GPIO.output(in3,GPIO.LOW)
              GPIO.output(in4,GPIO.HIGH)
              sleep(0.03)
              self.procesandopet.setValue(i)
              
          GPIO.output(in3,GPIO.LOW)
          GPIO.output(in4,GPIO.LOW)
          
          self.timer.timeout.disconnect(self.progreso)
          
          rechazada_ventana.show()
          self.close()
          rechazada_ventana.f_quees()
          
    def closeEvent(self, event):
        #self.timer.stop()  # Detener el temporizador al cerrar la ventana
        event.accept()

#clase rechazada rechazada
class rechazada(QMainWindow):

    def __init__(self, parent=None):
        super(rechazada, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/invalida.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.regresar.clicked.connect(self.atras)
        
        
        
    #funcion que evalua que es
    def f_quees(self):    
        if cargando.quees==1:
          self.label_2.setText("Es PET o Aluminio pero contiene liquido\n o supera el peso admitido")
          
        if cargando.quees==0:
          self.label_2.setText("Material no valido")
    
    #funcion regresar
    def atras(self):
        self.close()
        agregarpet_ventana.show()
        agregarpet_ventana.cronometrolleno()
        workbook.save('data.xlsx')
        

#clase aceptada
class aceptada(QMainWindow):

    def __init__(self, parent=None):
        super(aceptada, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/aceptada.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.continuar.clicked.connect(self.cont)
        
    #funcion continuar 
    def cont(self):
        self.close()
        agregarpet_ventana.show()
        agregarpet_ventana.cronometrolleno()
        workbook.save('data.xlsx')

#clase aceptada LATA (RVM añadido)
class aceptadaLata(QMainWindow):

    def __init__(self, parent=None):
        super(aceptadaLata, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/aceptada_Lata.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.continuar.clicked.connect(self.cont)
        
    #funcion continuar 
    def cont(self):
        self.close()
        agregarpet_ventana.show()
        agregarpet_ventana.cronometrolleno()
        workbook.save('data.xlsx')

        
#clase agregar pet
class agregarpet(QMainWindow):

    def __init__(self, parent=None):
        super(agregarpet, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/agregarbotellas.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.botonsi.clicked.connect(self.si)
        self.botonno.clicked.connect(self.no)
        
    def cronometrolleno(self):
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.eva_contenedor)
        self.timer.start(1000)
        
        
        
    def eva_contenedor(self):
        #Condicion que evalua si se lleno el almacenamiento en el paso anterior
        if (principal.dist < principal.distancia_lleno) :
              self.label.setText("¡ALMACENAMIENTO LLENO!,\nYa no hay espacio \npara agregar más\n, sal y vacía el contenedor")
              self.botonno.setText("Salir")
              self.botonsi.hide()
        else:
              self.label.setText("¿Quieres ingresar \nmás residuos?")
              self.botonno.setText("No")
              self.botonsi.show()
        
        
    #funcion si ingresar mas botellas
    def si(self):
        
        ingresopet_ventana.show()
        self.close()
        self.timer.timeout.disconnect(self.eva_contenedor)      

    #funcion no ingresar mas botellas
    def no(self):
        fin_ventana.show()
        fin_ventana.f_qr()
        self.close()
        self.timer.timeout.disconnect(self.eva_contenedor)

#clase fin del proceso
class fin(QMainWindow):

    def __init__(self, parent=None):
        super(fin, self).__init__(parent)
        loadUi('/home/pi/Desktop/hmi_final_v10/finproceso.ui', self)
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.regresar.clicked.connect(self.back)
        self.lcdNumber_3.setMode(QLCDNumber.Dec)
        
        self.ntbotellas.setMode(QLCDNumber.Dec)
      
        
    def f_qr(self):
        
        # == Actualizar saldo acumulado en la base de datos == # (RVM añadido)
        try:
            conn = sqlite3.connect("/home/pi/Desktop/hmi_final_v10/BaseDatos/RVM_DB.db")
            cursor = conn.cursor()
            cursor.execute("UPDATE usuarios SET saldo = saldo + ? WHERE id = ?", (principal.saldo_actual, principal.idUsuario))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Error al guardar saldo final: {e}")

        #Setear saldo y numero de material ingresado
        self.lcdNumber_3.display(principal.contadordia) #Cuantos residuos se ingresaron
        self.ntbotellas.display(principal.saldo_actual) #Puntos ganados en el proceso
        
        #instrucciones que describen lo que se muestra en el codigo qr
        # ~ if principal.contadorusuario == 0:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/FpT6cbZzr7MrC1su/?mibextid=WC7FNe")
        # ~ elif principal.contadorusuario == 1:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/YmymPtXkTckiSjaF/?mibextid=WC7FNe")
        # ~ elif principal.contadorusuario == 2:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/izR7TjUpgEBpnoc3/?mibextid=WC7FNe")
        # ~ elif principal.contadorusuario == 3:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/UvoLFo4jE1GJSc4A/?mibextid=WC7FNe")
        # ~ elif principal.contadorusuario == 4:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/R8vXB7nJKSvJmUxE/?mibextid=WC7FNe")
        # ~ elif principal.contadorusuario == 5:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/i7jkRGkSTcvx74tL/?mibextid=WC7FNe")
        # ~ elif principal.contadorusuario == 6:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/umcUN4NNVU7JF49U/?mibextid=WC7FNe")
        # ~ elif principal.contadorusuario == 7:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/qXsdj829WDjuamsK/?mibextid=WC7FNe")
        # ~ elif principal.contadorusuario == 8:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/2Gyjp4CFeLX2SV8D/?mibextid=WC7FNe")
        # ~ elif principal.contadorusuario == 9:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/g2V3Y7TmK9DHvayE/?mibextid=WC7FNe")
        # ~ elif principal.contadorusuario == 10:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/Y5R1bMwPvS31hWyc/?mibextid=WC7FNe")
        # ~ elif principal.contadorusuario > 10:
            # ~ img = qrcode.make("https://www.facebook.com/share/p/S2LFjpVNqwrVCz16/?mibextid=WC7FNe")
        
        url = f"https://tt-rvm.vercel.app/?saldo={principal.saldo_actual}"
        
        img = qrcode.make(url)
        
        f = open("/home/pi/Desktop/hmi_final_v10/qr.png", "wb")
        img.save(f)
        f.close()
        
        self.pixmap = QPixmap("/home/pi/Desktop/hmi_final_v10/qr.png")
        smaller_pixmap = self.pixmap.scaled(480, 480, Qt.KeepAspectRatio, Qt.FastTransformation)
        self.qr.setPixmap(smaller_pixmap)
        
      
        
    #funcion volver
    def back(self):
        principal_ventana.show()
        self.close()
        principal.contadorusuario=0




if __name__ == "__main__":
    app = QApplication(sys.argv)
    ####----------declaracion de instancias---------------------
    

    fondo_ventana=fondo()
    estadisticas_ventana=estadisticas()
    principal_ventana = principal()
    ingresopet_ventana = ingresopet()
    cargando_ventana = cargando()
    aceptada_ventana = aceptada()
    aceptada_ventana_lata = aceptadaLata() #Clase latas (RVM añadido)
    rechazada_ventana = rechazada()
    agregarpet_ventana= agregarpet()
    fin_ventana= fin()
    
    fondo_ventana.show()
    principal_ventana.show()
    sys.exit(app.exec_())
