import os
print("USANDO BD EN:", os.path.abspath("pro.db"))
from flask import Flask, render_template, request, redirect, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_bcrypt import Bcrypt
from datetime import datetime, timedelta

app = Flask(__name__)
app.config['SECRET_KEY'] = 'pro'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///pro.db'

db = SQLAlchemy(app)
login_manager = LoginManager(app)
bcrypt = Bcrypt(app)

# ================= MODELOS =================
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True)
    password = db.Column(db.String(200))

class Mantenimiento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    maquina = db.Column(db.String(100))
    tipo = db.Column(db.String(50))
    tecnico = db.Column(db.String(50))
    fecha = db.Column(db.String(50))
    proximo = db.Column(db.String(50))

    area = db.Column(db.String(50))
    tiempo_paro = db.Column(db.Float)
    motivo = db.Column(db.String(100))

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ================= LOGIN =================
@app.route('/', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and bcrypt.check_password_hash(user.password, request.form['password']):
            login_user(user)
            return redirect('/dashboard')
    return render_template('login.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        pw = bcrypt.generate_password_hash(request.form['password']).decode('utf-8')
        db.session.add(User(username=request.form['username'], password=pw))
        db.session.commit()
        return redirect('/')
    return render_template('register.html')

@app.route('/logout')
def logout():
    logout_user()
    return redirect('/')

# ================= DASHBOARD =================
@app.route('/dashboard')
@login_required
def dashboard():
    datos = Mantenimiento.query.all()
    return render_template('dashboard.html', datos=datos)

# ================= AGREGAR =================
@app.route('/add', methods=['POST'])
@login_required
def add():

    datos_maquina = Mantenimiento.query.filter_by(
        maquina=request.form['maquina']
    ).all()

    # ===== MTBF AUTOMÁTICO =====
    if len(datos_maquina) >= 2:
        fechas = [datetime.strptime(d.fecha, '%Y-%m-%d') for d in datos_maquina]
        fechas.sort()

        intervalos = [(fechas[i] - fechas[i-1]).days for i in range(1,len(fechas))]
        mtbf = sum(intervalos)/len(intervalos)

        proximo = datetime.now() + timedelta(days=mtbf)
        proximo = proximo.strftime('%Y-%m-%d')
    else:
        proximo = request.form['proximo']

    nuevo = Mantenimiento(
        maquina=request.form['maquina'],
        tipo=request.form['tipo'],
        tecnico=current_user.username,
        fecha=datetime.now().strftime('%Y-%m-%d'),
        proximo=proximo,
        area=request.form['area'],
        tiempo_paro=float(request.form['tiempo_paro']),
        motivo=request.form['motivo']
    )

    db.session.add(nuevo)
    db.session.commit()

    return redirect('/dashboard')

# ================= ELIMINAR =================
@app.route('/delete/<int:id>')
@login_required
def delete(id):
    m = Mantenimiento.query.get(id)
    db.session.delete(m)
    db.session.commit()
    return redirect('/dashboard')

# ================= EDITAR =================
@app.route('/edit/<int:id>', methods=['POST'])
@login_required
def edit(id):
    m = Mantenimiento.query.get(id)

    m.maquina = request.form['maquina']
    m.tipo = request.form['tipo']
    m.area = request.form['area']
    m.proximo = request.form['proximo']
    m.tiempo_paro = float(request.form['tiempo_paro'])
    m.motivo = request.form['motivo']

    db.session.commit()
    return redirect('/dashboard')

# ================= API =================
@app.route('/api')
def api():
    data = Mantenimiento.query.all()
    return jsonify([
        {
            "maquina": d.maquina,
            "tipo": d.tipo,
            "area": d.area,
            "tiempo_paro": d.tiempo_paro,
            "motivo": d.motivo,
            "fecha": d.fecha
        } for d in data
    ])
# ================= INIT =================
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
    


"""
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<div class="container">
<h2>Login</h2>
<form method="POST">
<input class="form-control" name="username">
<input class="form-control" name="password" type="password">
<button class="btn btn-primary">Entrar</button>
</form>
<a href="/register">Registrarse</a>
</div>
"""

# register.html
"""
<div class="container">
<h2>Registro</h2>
<form method="POST">
<input name="username">
<input name="password" type="password">
<button>Registrar</button>
</form>
</div>
"""

# dashboard.html
"""
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>

<div class="container">
<h2>Dashboard</h2>

<form method="POST" action="/add">
<input name="maquina" placeholder="Máquina">
<input name="tipo" placeholder="Tipo">
<input name="descripcion">
<input name="tiempo">
<input name="proximo">
<button>Agregar</button>
</form>

<table class="table">
<tr><th>Máquina</th><th>Tipo</th><th>Técnico</th><th>Acción</th></tr>
{% for d in datos %}
<tr>
<td>{{d.maquina}}</td>
<td>{{d.tipo}}</td>
<td>{{d.tecnico}}</td>
<td><a href="/delete/{{d.id}}">Eliminar</a></td>
</tr>
{% endfor %}
</table>

<canvas id="grafica"></canvas>

<script>
fetch('/api/mantenimientos')
.then(res=>res.json())
.then(data=>{
 let conteo = {};
 data.forEach(d=>{
  conteo[d.tipo]=(conteo[d.tipo]||0)+1;
 });
 new Chart(document.getElementById('grafica'),{
  type:'bar',
  data:{labels:Object.keys(conteo),datasets:[{data:Object.values(conteo)}]}
 });
});
</script>

</div>
"""

# ================= HOSTING =================
# Para producción:
# 1. Usar gunicorn
# 2. Subir a Render / Railway / AWS
# 3. Base de datos PostgreSQL
