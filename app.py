import os
from io import BytesIO
from datetime import datetime, date

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from sqlalchemy import func, text

from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'boutique_atlantis_secure_2026')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///database.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'webp'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def guardar_imagen_prenda(file):
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S%f_')
        nombre_archivo = 'prenda_' + timestamp + filename
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], nombre_archivo))
        return nombre_archivo
    return None

def obtener_fondo_dashboard():
    for ext in ('png', 'jpg', 'jpeg', 'webp'):
        ruta = os.path.join(app.config['UPLOAD_FOLDER'], f'fondo_dashboard.{ext}')
        if os.path.exists(ruta):
            return f'uploads/fondo_dashboard.{ext}'
    for ext in ('png', 'jpg', 'jpeg', 'webp'):
        ruta_prev = os.path.join(app.config['UPLOAD_FOLDER'], f'imagen_principal_dashboard.{ext}')
        if os.path.exists(ruta_prev):
            return f'uploads/imagen_principal_dashboard.{ext}'
    return None

def limpiar_archivos_fondo_dashboard():
    for prefijo in ('fondo_dashboard', 'imagen_principal_dashboard'):
        for ext in ('png', 'jpg', 'jpeg', 'webp'):
            ruta = os.path.join(app.config['UPLOAD_FOLDER'], f'{prefijo}.{ext}')
            if os.path.exists(ruta):
                os.remove(ruta)

def asegurar_columnas_venta():
    with db.engine.begin() as conn:
        columnas = [row[1] for row in conn.execute(text("PRAGMA table_info(venta)")).fetchall()]
        if 'cliente_nombre' not in columnas:
            conn.execute(text("ALTER TABLE venta ADD COLUMN cliente_nombre VARCHAR(120)"))
        if 'cliente_id_nit' not in columnas:
            conn.execute(text("ALTER TABLE venta ADD COLUMN cliente_id_nit VARCHAR(40)"))
        if 'cliente_celular' not in columnas:
            conn.execute(text("ALTER TABLE venta ADD COLUMN cliente_celular VARCHAR(30)"))

def asegurar_columnas_variante():
    with db.engine.begin() as conn:
        columnas = [row[1] for row in conn.execute(text("PRAGMA table_info(producto_variante)")).fetchall()]
        if 'imagen' not in columnas:
            conn.execute(text("ALTER TABLE producto_variante ADD COLUMN imagen VARCHAR(255)"))

class Usuario(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    rol = db.Column(db.String(20), nullable=False)
    telefono = db.Column(db.String(20), nullable=True)
    ci = db.Column(db.String(20), nullable=True)
    foto = db.Column(db.String(255), nullable=True, default='default_user.png')
    en_linea = db.Column(db.Boolean, default=False)

class Categoria(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), nullable=False, unique=True)
    productos = db.relationship('ProductoBase', backref='categoria', lazy=True)

class Marca(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), nullable=False, unique=True)
    productos = db.relationship('ProductoBase', backref='marca', lazy=True)

class ProductoBase(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    categoria_id = db.Column(db.Integer, db.ForeignKey('categoria.id'), nullable=False)
    marca_id = db.Column(db.Integer, db.ForeignKey('marca.id'), nullable=False)
    variantes = db.relationship('ProductoVariante', backref='producto', cascade='all, delete-orphan', lazy=True)

class ProductoVariante(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    producto_id = db.Column(db.Integer, db.ForeignKey('producto_base.id'), nullable=False)
    sku = db.Column(db.String(50), unique=True, nullable=False)
    talla = db.Column(db.String(10), nullable=False)
    color = db.Column(db.String(30), nullable=False)
    precio_compra = db.Column(db.Float, nullable=False)
    precio = db.Column(db.Float, nullable=False)
    stock_actual = db.Column(db.Integer, default=0)
    stock_minimo = db.Column(db.Integer, default=3)
    imagen = db.Column(db.String(255), nullable=True)

class Venta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.DateTime, default=datetime.now)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))
    usuario = db.relationship('Usuario', backref='ventas')
    cliente_nombre = db.Column(db.String(120), nullable=True)
    cliente_id_nit = db.Column(db.String(40), nullable=True)
    cliente_celular = db.Column(db.String(30), nullable=True)
    total = db.Column(db.Float, nullable=False)
    metodo_pago = db.Column(db.String(20), nullable=False)
    detalles = db.relationship('DetalleVenta', backref='venta', cascade='all, delete-orphan', lazy=True)

class DetalleVenta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    venta_id = db.Column(db.Integer, db.ForeignKey('venta.id'))
    variante_id = db.Column(db.Integer, db.ForeignKey('producto_variante.id'))
    variante = db.relationship('ProductoVariante')
    cantidad = db.Column(db.Integer, nullable=False)
    precio_unitario = db.Column(db.Float, nullable=False)
    subtotal = db.Column(db.Float, nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return Usuario.query.get(int(user_id))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = Usuario.query.filter_by(username=request.form['username']).first()
        if user and check_password_hash(user.password_hash, request.form['password']):
            login_user(user)
            user.en_linea = True
            db.session.commit()
            return redirect(url_for('dashboard'))
        flash('Usuario o contraseña incorrectos', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    current_user.en_linea = False
    db.session.commit()
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@app.route('/dashboard')
@login_required
def dashboard():
    alertas_stock = ProductoVariante.query.filter(ProductoVariante.stock_actual <= ProductoVariante.stock_minimo).all()
    total_inventario = db.session.query(func.sum(ProductoVariante.stock_actual)).scalar() or 0
    total_ventas_Bs = db.session.query(func.sum(Venta.total)).scalar() or 0.0
    total_transacciones = Venta.query.count()
    fondo_rel = obtener_fondo_dashboard()
    fondo_url = url_for('static', filename=fondo_rel) if fondo_rel else None
    return render_template(
        'dashboard.html',
        alertas=alertas_stock,
        total_inventario=total_inventario,
        total_ventas_Bs=total_ventas_Bs,
        total_transacciones=total_transacciones,
        fondo_url=fondo_url
    )

@app.route('/pos')
@login_required
def pos():
    return render_template('pos.html')

@app.route('/configuracion/qr', methods=['POST'])
@login_required
def actualizar_qr():
    if current_user.rol != 'propietario':
        abort(403)

    if 'qr_imagen' in request.files:
        file = request.files['qr_imagen']
        if file and allowed_file(file.filename):
            filename = 'qr_pago.png'
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            flash('Código QR de transferencia actualizado correctamente.', 'success')
        else:
            flash('Formato de imagen inválido.', 'danger')
    return redirect(url_for('dashboard'))

@app.route('/configuracion/fondo', methods=['POST'])
@login_required
def actualizar_fondo():
    if current_user.rol != 'propietario':
        abort(403)

    if 'fondo_imagen' in request.files:
        file = request.files['fondo_imagen']
        if file and allowed_file(file.filename):
            ext = file.filename.rsplit('.', 1)[1].lower()
            limpiar_archivos_fondo_dashboard()
            filename = f'fondo_dashboard.{ext}'
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            flash('Fondo del dashboard actualizado correctamente.', 'success')
        else:
            flash('Formato de imagen inválido (usa PNG, JPG, JPEG o WEBP).', 'danger')
    return redirect(url_for('dashboard'))

@app.route('/configuracion/fondo/restablecer', methods=['POST'])
@login_required
def restablecer_fondo():
    if current_user.rol != 'propietario':
        abort(403)

    limpiar_archivos_fondo_dashboard()
    flash('Fondo del dashboard restablecido.', 'success')
    return redirect(url_for('dashboard'))

@app.route('/inventario')
@login_required
def inventario():
    variantes = ProductoVariante.query.all()
    categorias = Categoria.query.all()
    marcas = Marca.query.all()
    return render_template('inventario.html', variantes=variantes, categorias=categorias, marcas=marcas)

@app.route('/inventario/pdf')
@login_required
def exportar_inventario_pdf():
    if current_user.rol != 'propietario':
        abort(403)

    variantes = ProductoVariante.query.join(ProductoBase).join(Categoria).join(Marca).order_by(Categoria.nombre, ProductoBase.nombre, ProductoVariante.sku).all()

    total_unidades = sum(v.stock_actual for v in variantes)
    total_costo = sum(v.precio_compra * v.stock_actual for v in variantes)
    total_venta = sum(v.precio * v.stock_actual for v in variantes)

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    story = []
    styles = getSampleStyleSheet()

    titulo_style = ParagraphStyle('IT1', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=16, alignment=1)
    sub_style = ParagraphStyle('IT2', parent=styles['Normal'], fontName='Helvetica', fontSize=9.5, alignment=1, textColor=colors.HexColor('#64748B'))
    body_style = ParagraphStyle('IB1', parent=styles['Normal'], fontName='Helvetica', fontSize=8.5)
    bold_style = ParagraphStyle('IB2', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=8.5)

    story.append(Paragraph("BOUTIQUE ATLANTIS", titulo_style))
    story.append(Paragraph(f"Inventario y Catálogo General de Prendas | Emitido: {datetime.now().strftime('%d/%m/%Y %H:%M')}", sub_style))
    story.append(Spacer(1, 12))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#CBD5E1'), spaceAfter=12))

    data = [[
        Paragraph("<b>SKU</b>", bold_style),
        Paragraph("<b>PRENDA / CATEGORÍA</b>", bold_style),
        Paragraph("<b>MARCA</b>", bold_style),
        Paragraph("<b>TALLA / COLOR</b>", bold_style),
        Paragraph("<b>COSTO (Bs.)</b>", bold_style),
        Paragraph("<b>PRECIO VENTA (Bs.)</b>", bold_style),
        Paragraph("<b>STOCK</b>", bold_style)
    ]]

    for v in variantes:
        data.append([
            Paragraph(v.sku, bold_style),
            Paragraph(f"{v.producto.nombre}<br/><font size='7.5' color='#64748B'>{v.producto.categoria.nombre}</font>", body_style),
            Paragraph(v.producto.marca.nombre, body_style),
            Paragraph(f"Talla: <b>{v.talla}</b> | Color: <b>{v.color}</b>", body_style),
            Paragraph(f"Bs. {v.precio_compra:.2f}", body_style),
            Paragraph(f"Bs. {v.precio:.2f}", bold_style),
            Paragraph(f"{v.stock_actual} unids.", body_style)
        ])

    data.append([
        Paragraph("", bold_style),
        Paragraph("<b>TOTAL GENERAL DEL INVENTARIO</b>", bold_style),
        Paragraph("", bold_style),
        Paragraph("", bold_style),
        Paragraph(f"<b>Bs. {total_costo:.2f}</b>", bold_style),
        Paragraph(f"<b>Bs. {total_venta:.2f}</b>", bold_style),
        Paragraph(f"<b>{total_unidades} unids.</b>", bold_style)
    ])

    tabla = Table(data, colWidths=[85, 195, 95, 145, 75, 85, 60], repeatRows=1)
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F1F5F9')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#FCE7F3')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))

    story.append(tabla)
    doc.build(story)
    buffer.seek(0)
    return send_file(buffer, as_attachment=False, mimetype='application/pdf', download_name=f"catalogo_boutique_atlantis_{date.today().strftime('%Y%m%d')}.pdf")

@app.route('/inventario/pdf/critico')
@login_required
def exportar_stock_critico_pdf():
    if current_user.rol != 'propietario':
        abort(403)

    variantes = (
        ProductoVariante.query
        .join(ProductoBase)
        .join(Categoria)
        .join(Marca)
        .filter(ProductoVariante.stock_actual <= ProductoVariante.stock_minimo)
        .order_by(ProductoVariante.stock_actual.asc(), Categoria.nombre, ProductoBase.nombre, ProductoVariante.sku)
        .all()
    )

    total_unidades = sum(v.stock_actual for v in variantes)
    total_costo = sum(v.precio_compra * v.stock_actual for v in variantes)
    total_venta = sum(v.precio * v.stock_actual for v in variantes)

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    story = []
    styles = getSampleStyleSheet()

    titulo_style = ParagraphStyle('SC1', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=16, alignment=1)
    sub_style = ParagraphStyle('SC2', parent=styles['Normal'], fontName='Helvetica', fontSize=9.5, alignment=1, textColor=colors.HexColor('#64748B'))
    body_style = ParagraphStyle('SCB1', parent=styles['Normal'], fontName='Helvetica', fontSize=8.5)
    bold_style = ParagraphStyle('SCB2', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=8.5)

    story.append(Paragraph("BOUTIQUE ATLANTIS", titulo_style))
    story.append(Paragraph(f"Reporte de Stock Crítico (Stock Actual menor o igual a Stock Mínimo) | Emitido: {datetime.now().strftime('%d/%m/%Y %H:%M')}", sub_style))
    story.append(Spacer(1, 12))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#CBD5E1'), spaceAfter=12))

    data = [[
        Paragraph("<b>SKU</b>", bold_style),
        Paragraph("<b>PRENDA / CATEGORÍA</b>", bold_style),
        Paragraph("<b>MARCA</b>", bold_style),
        Paragraph("<b>TALLA / COLOR</b>", bold_style),
        Paragraph("<b>COSTO (Bs.)</b>", bold_style),
        Paragraph("<b>PRECIO VENTA (Bs.)</b>", bold_style),
        Paragraph("<b>STOCK / MÍN.</b>", bold_style)
    ]]

    for v in variantes:
        data.append([
            Paragraph(v.sku, bold_style),
            Paragraph(f"{v.producto.nombre}<br/><font size='7.5' color='#64748B'>{v.producto.categoria.nombre}</font>", body_style),
            Paragraph(v.producto.marca.nombre, body_style),
            Paragraph(f"Talla: <b>{v.talla}</b> | Color: <b>{v.color}</b>", body_style),
            Paragraph(f"Bs. {v.precio_compra:.2f}", body_style),
            Paragraph(f"Bs. {v.precio:.2f}", bold_style),
            Paragraph(f"<b>{v.stock_actual}</b> / {v.stock_minimo} unids.", bold_style)
        ])

    data.append([
        Paragraph("", bold_style),
        Paragraph("<b>TOTAL STOCK CRÍTICO</b>", bold_style),
        Paragraph("", bold_style),
        Paragraph("", bold_style),
        Paragraph(f"<b>Bs. {total_costo:.2f}</b>", bold_style),
        Paragraph(f"<b>Bs. {total_venta:.2f}</b>", bold_style),
        Paragraph(f"<b>{total_unidades} unids.</b>", bold_style)
    ])

    tabla = Table(data, colWidths=[85, 195, 95, 145, 75, 85, 60], repeatRows=1)
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F1F5F9')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#FFE4E6')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))

    story.append(tabla)
    doc.build(story)
    buffer.seek(0)
    return send_file(buffer, as_attachment=False, mimetype='application/pdf', download_name=f"stock_critico_boutique_atlantis_{date.today().strftime('%Y%m%d')}.pdf")

@app.route('/inventario/agregar_producto', methods=['POST'])
@login_required
def agregar_producto():
    if current_user.rol != 'propietario':
        abort(403)

    nombre = request.form['nombre'].strip()
    cat_nombre = (request.form.get('categoria_nombre') or '').strip()
    marca_nombre = (request.form.get('marca_nombre') or '').strip()

    if not nombre or not cat_nombre or not marca_nombre:
        flash('Debes completar el nombre, la categoría y la marca.', 'danger')
        return redirect(url_for('inventario'))

    cat = Categoria.query.filter(func.lower(Categoria.nombre) == cat_nombre.lower()).first()
    if not cat:
        cat = Categoria(nombre=cat_nombre)
        db.session.add(cat)
        db.session.flush()

    marca = Marca.query.filter(func.lower(Marca.nombre) == marca_nombre.lower()).first()
    if not marca:
        marca = Marca(nombre=marca_nombre)
        db.session.add(marca)
        db.session.flush()

    prod = ProductoBase(nombre=nombre, categoria_id=cat.id, marca_id=marca.id)
    db.session.add(prod)
    db.session.flush()

    sku = request.form['sku'].strip()
    talla = request.form['talla'].strip()
    color = request.form['color'].strip()
    p_compra = float(request.form['precio_compra'])
    p_venta = float(request.form['precio_venta'])
    stock = int(request.form['stock_actual'])
    imagen_guardada = guardar_imagen_prenda(request.files.get('imagen'))

    var = ProductoVariante(
        producto_id=prod.id,
        sku=sku,
        talla=talla,
        color=color,
        precio_compra=p_compra,
        precio=p_venta,
        stock_actual=stock,
        imagen=imagen_guardada
    )
    db.session.add(var)
    db.session.commit()
    flash('Prenda agregada exitosamente.', 'success')
    return redirect(url_for('inventario'))

@app.route('/inventario/editar_variante/<int:id>', methods=['POST'])
@login_required
def editar_variante(id):
    if current_user.rol != 'propietario':
        abort(403)
    var = ProductoVariante.query.get_or_404(id)
    var.sku = request.form['sku']
    var.talla = request.form['talla']
    var.color = request.form['color']
    var.precio_compra = float(request.form['precio_compra'])
    var.precio = float(request.form['precio_venta'])
    var.stock_actual = int(request.form['stock_actual'])
    nueva_imagen = guardar_imagen_prenda(request.files.get('imagen'))
    if nueva_imagen:
        var.imagen = nueva_imagen
    db.session.commit()
    flash('Variante actualizada correctamente.', 'success')
    return redirect(url_for('inventario'))

@app.route('/inventario/eliminar/<int:id>', methods=['POST'])
@login_required
def eliminar_variante(id):
    if current_user.rol != 'propietario':
        abort(403)
    var = ProductoVariante.query.get_or_404(id)
    db.session.delete(var)
    db.session.commit()
    flash('Artículo eliminado.', 'success')
    return redirect(url_for('inventario'))

@app.route('/usuarios')
@login_required
def gestionar_usuarios():
    if current_user.rol != 'propietario':
        abort(403)
    usuarios = Usuario.query.all()
    return render_template('usuarios.html', usuarios=usuarios)

@app.route('/usuarios/crear', methods=['POST'])
@login_required
def crear_usuario():
    if current_user.rol != 'propietario':
        abort(403)

    username = request.form['username']
    nombre = request.form['nombre']
    password = request.form['password']
    rol = request.form['rol']
    telefono = request.form.get('telefono', '')
    ci = request.form.get('ci', '')

    if Usuario.query.filter_by(username=username).first():
        flash('El nombre de usuario ya existe.', 'danger')
        return redirect(url_for('gestionar_usuarios'))

    nombre_archivo_foto = 'default_user.png'
    if 'foto' in request.files:
        file = request.files['foto']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime('%Y%m%d%H%M%S_')
            nombre_archivo_foto = timestamp + filename
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], nombre_archivo_foto))

    nuevo_user = Usuario(
        username=username,
        nombre=nombre,
        password_hash=generate_password_hash(password),
        rol=rol,
        telefono=telefono,
        ci=ci,
        foto=nombre_archivo_foto,
        en_linea=False
    )
    db.session.add(nuevo_user)
    db.session.commit()
    flash(f'Usuario {nombre} registrado exitosamente.', 'success')
    return redirect(url_for('gestionar_usuarios'))

@app.route('/usuarios/editar/<int:id>', methods=['POST'])
@login_required
def editar_usuario(id):
    if current_user.rol != 'propietario':
        abort(403)

    user = Usuario.query.get_or_404(id)
    user.nombre = request.form['nombre']
    user.username = request.form['username']
    user.rol = request.form['rol']
    user.telefono = request.form.get('telefono', '')
    user.ci = request.form.get('ci', '')

    nuevo_pass = request.form.get('password')
    if nuevo_pass and len(nuevo_pass.strip()) > 0:
        user.password_hash = generate_password_hash(nuevo_pass)

    if 'foto' in request.files:
        file = request.files['foto']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime('%Y%m%d%H%M%S_')
            user.foto = timestamp + filename
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], user.foto))

    db.session.commit()
    flash(f'Datos del usuario {user.nombre} actualizados correctamente.', 'success')
    return redirect(url_for('gestionar_usuarios'))

@app.route('/usuarios/eliminar/<int:id>', methods=['POST'])
@login_required
def eliminar_usuario(id):
    if current_user.rol != 'propietario':
        abort(403)
    if id == current_user.id:
        flash('No puedes eliminar tu propia cuenta activa.', 'danger')
        return redirect(url_for('gestionar_usuarios'))

    user = Usuario.query.get_or_404(id)
    db.session.delete(user)
    db.session.commit()
    flash('Usuario eliminado del sistema.', 'success')
    return redirect(url_for('gestionar_usuarios'))

@app.route('/ventas/historial')
@login_required
def historial_ventas():
    if current_user.rol != 'propietario':
        abort(403)
    fecha_filtro = request.args.get('fecha')
    vendedor_id = request.args.get('vendedor_id')
    query = Venta.query
    if fecha_filtro:
        try:
            f_obj = datetime.strptime(fecha_filtro, '%Y-%m-%d').date()
            query = query.filter(func.date(Venta.fecha) == f_obj)
        except ValueError:
            pass
    if vendedor_id and vendedor_id.isdigit():
        query = query.filter(Venta.usuario_id == int(vendedor_id))
    ventas = query.order_by(Venta.fecha.desc()).all()
    vendedores = Usuario.query.all()
    return render_template('historial_ventas.html', ventas=ventas, vendedores=vendedores, fecha_actual=fecha_filtro or '', vendedor_sel=vendedor_id or '')

@app.route('/caja/cierre', methods=['GET', 'POST'])
@login_required
def cierre_caja():
    hoy = date.today()
    ventas_hoy = Venta.query.filter(func.date(Venta.fecha) == hoy).all()
    total_efectivo = sum(v.total for v in ventas_hoy if v.metodo_pago == 'Efectivo')
    total_qr = sum(v.total for v in ventas_hoy if v.metodo_pago == 'QR')
    total_general_hoy = total_efectivo + total_qr
    diferencia = 0.0
    efectivo_declarado = None
    if request.method == 'POST':
        try:
            efectivo_declarado = float(request.form['efectivo_declarado'])
            diferencia = efectivo_declarado - total_efectivo
        except ValueError:
            flash('Monto declarado inválido.', 'danger')
    return render_template('cierre_caja.html', total_efectivo=total_efectivo, total_qr=total_qr, total_general_hoy=total_general_hoy, cantidad_ventas=len(ventas_hoy), efectivo_declarado=efectivo_declarado, diferencia=diferencia, hoy=hoy.strftime('%d/%m/%Y'))

@app.route('/api/inventario/lista')
@login_required
def api_inventario_lista():
    variantes = ProductoVariante.query.all()
    resultado = []
    for v in variantes:
        imagen_url = url_for('static', filename=f"uploads/{v.imagen}") if v.imagen else None
        resultado.append({
            'id': v.id,
            'sku': v.sku,
            'nombre': v.producto.nombre,
            'marca': v.producto.marca.nombre,
            'categoria': v.producto.categoria.nombre,
            'talla': v.talla,
            'color': v.color,
            'precio': v.precio,
            'stock': v.stock_actual,
            'imagen_url': imagen_url
        })
    return jsonify(resultado)

@app.route('/api/procesar_venta', methods=['POST'])
@login_required
def procesar_venta():
    data = request.json or {}
    items = data.get('items', [])
    metodo = data.get('metodo_pago', 'Efectivo')
    cliente_nombre = (data.get('cliente_nombre') or '').strip()
    cliente_id_nit = (data.get('cliente_id_nit') or '').strip()
    cliente_celular = (data.get('cliente_celular') or '').strip()

    if not items:
        return jsonify({'error': 'Carrito vacío'}), 400
    total_venta = 0
    detalles_nuevos = []
    for item in items:
        var = ProductoVariante.query.get(item['id'])
        if not var or var.stock_actual < item['cantidad']:
            return jsonify({'error': 'Stock insuficiente'}), 400
        subtotal = var.precio * item['cantidad']
        total_venta += subtotal
        var.stock_actual -= item['cantidad']
        detalles_nuevos.append(DetalleVenta(variante_id=var.id, cantidad=item['cantidad'], precio_unitario=var.precio, subtotal=subtotal))

    nueva_venta = Venta(
        usuario_id=current_user.id,
        cliente_nombre=cliente_nombre or 'Consumidor Final',
        cliente_id_nit=cliente_id_nit or 'S/N',
        cliente_celular=cliente_celular or 'S/N',
        total=total_venta,
        metodo_pago=metodo
    )
    db.session.add(nueva_venta)
    db.session.flush()
    for detalle in detalles_nuevos:
        detalle.venta_id = nueva_venta.id
        db.session.add(detalle)
    db.session.commit()
    return jsonify({'success': True, 'venta_id': nueva_venta.id, 'total': total_venta})

@app.route('/api/reportes/datos')
@login_required
def api_datos_reportes():
    top_productos = db.session.query(ProductoBase.nombre, func.sum(DetalleVenta.cantidad).label('total_vendido')).join(ProductoVariante, ProductoVariante.producto_id == ProductoBase.id).join(DetalleVenta, DetalleVenta.variante_id == ProductoVariante.id).group_by(ProductoBase.id).order_by(func.sum(DetalleVenta.cantidad).desc()).limit(5).all()
    labels_top = [p[0] for p in top_productos]
    valores_top = [int(p[1]) for p in top_productos]
    criticos = ProductoVariante.query.filter(ProductoVariante.stock_actual <= ProductoVariante.stock_minimo).count()
    normales = ProductoVariante.query.filter(ProductoVariante.stock_actual > ProductoVariante.stock_minimo).count()
    return jsonify({'top_productos': {'labels': labels_top, 'valores': valores_top}, 'stock_estado': {'criticos': criticos, 'normales': normales}})

@app.route('/venta/pdf/<int:venta_id>')
@login_required
def generar_pdf_venta(venta_id):
    venta = Venta.query.get_or_404(venta_id)
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    story = []
    styles = getSampleStyleSheet()
    titulo_style = ParagraphStyle('T1', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=18, alignment=1)
    subtitulo_style = ParagraphStyle('T2', parent=styles['Normal'], fontName='Helvetica', fontSize=10, alignment=1, textColor=colors.HexColor('#64748B'))
    body_style = ParagraphStyle('B1', parent=styles['Normal'], fontName='Helvetica', fontSize=9)
    bold_style = ParagraphStyle('B2', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9)

    story.append(Paragraph("BOUTIQUE ATLANTIS", titulo_style))
    story.append(Paragraph("Nota de Venta Oficial", subtitulo_style))
    story.append(Spacer(1, 15))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#CBD5E1'), spaceAfter=15))

    info_data = [
        [Paragraph(f"<b>N° NOTA:</b> {venta.id:06d}", body_style), Paragraph(f"<b>FECHA:</b> {venta.fecha.strftime('%d/%m/%Y %H:%M')}", body_style)],
        [Paragraph(f"<b>ATENDIDO POR:</b> {venta.usuario.nombre}", body_style), Paragraph(f"<b>MÉTODO PAGO:</b> {venta.metodo_pago}", body_style)],
        [Paragraph(f"<b>CLIENTE / RAZÓN SOCIAL:</b> {venta.cliente_nombre or 'Consumidor Final'}", body_style), Paragraph(f"<b>ID / NIT:</b> {venta.cliente_id_nit or 'S/N'}", body_style)],
        [Paragraph(f"<b>CELULAR:</b> {venta.cliente_celular or 'S/N'}", body_style), Paragraph("", body_style)]
    ]
    story.append(Table(info_data, colWidths=[270, 270]))
    story.append(Spacer(1, 15))

    p_data = [[Paragraph("<b>CANT.</b>", bold_style), Paragraph("<b>PRENDA / MARCA / ATRIBUTOS</b>", bold_style), Paragraph("<b>P. UNIT (Bs.)</b>", bold_style), Paragraph("<b>SUBTOTAL (Bs.)</b>", bold_style)]]
    for d in venta.detalles:
        p_data.append([
            Paragraph(str(d.cantidad), body_style),
            Paragraph(f"{d.variante.producto.nombre} - {d.variante.producto.marca.nombre} (Talla: {d.variante.talla}, Color: {d.variante.color})", body_style),
            Paragraph(f"Bs. {d.precio_unitario:.2f}", body_style),
            Paragraph(f"Bs. {d.subtotal:.2f}", body_style)
        ])
    t_items = Table(p_data, colWidths=[40, 330, 90, 80])
    t_items.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#F1F5F9')), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')), ('VALIGN', (0,0), (-1,-1), 'MIDDLE')]))
    story.append(t_items)
    story.append(Spacer(1, 15))
    tot_data = [["", Paragraph("<b>TOTAL A PAGAR:</b>", bold_style), Paragraph(f"<b>Bs. {venta.total:.2f}</b>", bold_style)]]
    story.append(Table(tot_data, colWidths=[270, 190, 80]))
    doc.build(story)
    buffer.seek(0)
    return send_file(buffer, as_attachment=False, mimetype='application/pdf', download_name=f'nota_{venta.id}.pdf')

@app.route('/reportes/pdf')
@login_required
def exportar_reporte_pdf():
    if current_user.rol != 'propietario':
        abort(403)
    fecha_filtro = request.args.get('fecha')
    vendedor_id = request.args.get('vendedor_id')
    query = Venta.query
    titulo_filtro = "Reporte General Consolidado"
    if fecha_filtro:
        try:
            f_obj = datetime.strptime(fecha_filtro, '%Y-%m-%d').date()
            query = query.filter(func.date(Venta.fecha) == f_obj)
            titulo_filtro = f"Reporte de Ventas - Fecha: {f_obj.strftime('%d/%m/%Y')}"
        except ValueError:
            pass
    if vendedor_id and vendedor_id.isdigit():
        vend_obj = Usuario.query.get(int(vendedor_id))
        if vend_obj:
            query = query.filter(Venta.usuario_id == int(vendedor_id))
            titulo_filtro += f" (Vendedor: {vend_obj.nombre})"

    ventas_filtradas = query.order_by(Venta.fecha.desc()).all()
    total_recaudado = sum(v.total for v in ventas_filtradas)
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    story = []
    styles = getSampleStyleSheet()
    titulo_style = ParagraphStyle('RT1', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=16, alignment=1)
    sub_style = ParagraphStyle('RT2', parent=styles['Normal'], fontName='Helvetica', fontSize=10, alignment=1, textColor=colors.HexColor('#64748B'))
    body_style = ParagraphStyle('RB1', parent=styles['Normal'], fontName='Helvetica', fontSize=9)
    bold_style = ParagraphStyle('RB2', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9)

    story.append(Paragraph("BOUTIQUE ATLANTIS", titulo_style))
    story.append(Paragraph(titulo_filtro, sub_style))
    story.append(Spacer(1, 15))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#CBD5E1'), spaceAfter=15))

    h_data = [[Paragraph("<b>FOLIO</b>", bold_style), Paragraph("<b>FECHA / HORA</b>", bold_style), Paragraph("<b>VENDEDOR</b>", bold_style), Paragraph("<b>PAGO</b>", bold_style), Paragraph("<b>TOTAL (Bs.)</b>", bold_style)]]
    for v in ventas_filtradas:
        h_data.append([Paragraph(f"#{v.id:06d}", body_style), Paragraph(v.fecha.strftime('%d/%m/%Y %H:%M'), body_style), Paragraph(v.usuario.nombre, body_style), Paragraph(v.metodo_pago, body_style), Paragraph(f"Bs. {v.total:.2f}", body_style)])
    t_hist = Table(h_data, colWidths=[60, 110, 150, 90, 120])
    t_hist.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#F1F5F9')), ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')), ('VALIGN', (0,0), (-1,-1), 'MIDDLE')]))
    story.append(t_hist)
    story.append(Spacer(1, 15))
    tot_data = [[Paragraph(f"<b>Total Transacciones: {len(ventas_filtradas)}</b>", bold_style), Paragraph(f"<b>Recaudación Total: Bs. {total_recaudado:.2f}</b>", bold_style)]]
    story.append(Table(tot_data, colWidths=[270, 270]))
    doc.build(story)
    buffer.seek(0)
    return send_file(buffer, as_attachment=False, mimetype='application/pdf', download_name='reporte_filtrado_atlantis.pdf')

def inicializar_base_datos():
    try:
        with app.app_context():
            db.create_all()
            asegurar_columnas_venta()
            asegurar_columnas_variante()

            if not Usuario.query.filter_by(username='propietario').first():
                prop = Usuario(
                    username='propietario',
                    password_hash=generate_password_hash('admin123'),
                    nombre='Edwin Omar Apaza Ajnota',
                    rol='propietario',
                    telefono='75231749',
                    ci='12956469 LP',
                    en_linea=True
                )
                vend = Usuario(
                    username='vendedor',
                    password_hash=generate_password_hash('vend123'),
                    nombre='Carlos Vendedor',
                    rol='vendedor',
                    telefono='71111111',
                    ci='7000000 LP',
                    en_linea=False
                )
                vend2 = Usuario(
                    username='Ruth',
                    password_hash=generate_password_hash('ruth123'),
                    nombre='Ruth Pairumani Choque',
                    rol='vendedor',
                    telefono='67143598',
                    ci='4893122',
                    en_linea=False
                )
                db.session.add_all([prop, vend, vend2])
                db.session.commit()

            if not Categoria.query.first():
                c1 = Categoria(nombre="Poleras y Blusas")
                c2 = Categoria(nombre="Pantalones y Jeans")
                c3 = Categoria(nombre="Chaquetas y Abrigos")
                c4 = Categoria(nombre="Vestidos de Gala")
                c5 = Categoria(nombre="Calzado Femenino")
                c6 = Categoria(nombre="Accesorios & Carteras")

                m1 = Marca(nombre="Zara")
                m2 = Marca(nombre="Nike")
                m3 = Marca(nombre="Levi's")
                m4 = Marca(nombre="Mango")
                m5 = Marca(nombre="Studio F")
                m6 = Marca(nombre="GUESS")

                db.session.add_all([c1, c2, c3, c4, c5, c6, m1, m2, m3, m4, m5, m6])
                db.session.commit()

                prendas = [
                    ("Polera Oversize Estampada", c1, m1, [
                        ("POL-ZAR-01", "S", "Blanco", 45.0, 95.0, 15),
                        ("POL-ZAR-02", "M", "Negro", 45.0, 95.0, 10),
                        ("POL-ZAR-03", "L", "Rosado Pastel", 45.0, 95.0, 3)
                    ]),
                    ("Blusa Satinada Manga Larga", c1, m4, [
                        ("BLU-MAN-01", "S", "Champagne", 65.0, 130.0, 8),
                        ("BLU-MAN-02", "M", "Perla", 65.0, 130.0, 5)
                    ]),
                    ("Jean Slim Fit High Waist", c2, m3, [
                        ("JEA-LEV-01", "38", "Azul Indigo", 120.0, 250.0, 12),
                        ("JEA-LEV-02", "40", "Negro Washed", 120.0, 250.0, 2)
                    ]),
                    ("Pantalón Palazzo de Lino", c2, m1, [
                        ("PAN-ZAR-01", "S", "Beige", 90.0, 180.0, 7),
                        ("PAN-ZAR-02", "M", "Verde Olivo", 90.0, 180.0, 6)
                    ]),
                    ("Chaqueta Cuerina Biker", c3, m4, [
                        ("CHA-MAN-01", "M", "Café Oscuro", 180.0, 380.0, 5),
                        ("CHA-MAN-02", "L", "Negro", 180.0, 380.0, 1)
                    ]),
                    ("Abrigo Paño de Lana Elegante", c3, m5, [
                        ("ABR-STU-01", "M", "Camel", 250.0, 520.0, 4)
                    ]),
                    ("Vestido Cocktail Ajustado", c4, m5, [
                        ("VES-STU-01", "S", "Rojo Vinoso", 150.0, 320.0, 6),
                        ("VES-STU-02", "M", "Esmeralda", 150.0, 320.0, 2)
                    ]),
                    ("Vestido Noche Largo Satin", c4, m6, [
                        ("VES-GUE-01", "S", "Azul Noche", 220.0, 480.0, 3)
                    ]),
                    ("Zapatillas Urbanas Platform", c5, m2, [
                        ("ZAP-NIK-36", "36", "Blanco/Rosado", 140.0, 290.0, 10),
                        ("ZAP-NIK-37", "37", "Blanco/Negro", 140.0, 290.0, 8)
                    ]),
                    ("Cartera Cuero Monograma", c6, m6, [
                        ("CAR-GUE-01", "Única", "Negro Gold", 160.0, 350.0, 4)
                    ])
                ]

                for nombre_p, cat, marc, vars_list in prendas:
                    p_base = ProductoBase(nombre=nombre_p, categoria_id=cat.id, marca_id=marc.id)
                    db.session.add(p_base)
                    db.session.commit()

                    for sku, talla, color, pc, pv, stock in vars_list:
                        v = ProductoVariante(
                            producto_id=p_base.id,
                            sku=sku,
                            talla=talla,
                            color=color,
                            precio_compra=pc,
                            precio=pv,
                            stock_actual=stock
                        )
                        db.session.add(v)
                    db.session.commit()
    except Exception as e:
        app.logger.error(f"Error al inicializar base de datos: {e}")

inicializar_base_datos()

if __name__ == '__main__':
    app.run(debug=True)