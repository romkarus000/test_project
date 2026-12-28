from flask import Flask, render_template, request, redirect, url_for, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///wbs.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    nodes = db.relationship('WBSNode', backref='project', lazy=True, cascade='all, delete-orphan')

class WBSNode(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey('wbs_node.id'), nullable=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    owner = db.Column(db.String(100))
    planned_hours = db.Column(db.Float, default=0)
    actual_hours = db.Column(db.Float, default=0)
    status = db.Column(db.String(50), default='not_started')  # not_started, in_progress, completed
    percent_complete = db.Column(db.Integer, default=0)
    children = db.relationship('WBSNode', backref=db.backref('parent', remote_side=[id]), lazy='dynamic')

    def calculate_progress(self):
        """Рекурсивный расчёт прогресса по детям или собственный"""
        children = list(self.children)
        if not children:
            return self.percent_complete
        total = sum(child.calculate_progress() for child in children)
        return int(total / len(children)) if children else 0

@app.route('/')
def index():
    projects = Project.query.all()
    return render_template('index.html', projects=projects)

@app.route('/project/new', methods=['POST'])
def new_project():
    name = request.form.get('name')
    if name:
        project = Project(name=name, description=request.form.get('description', ''))
        db.session.add(project)
        db.session.commit()
        # Создаём корневой узел
        root = WBSNode(project_id=project.id, name=name, description='Корневой элемент проекта')
        db.session.add(root)
        db.session.commit()
    return redirect(url_for('index'))

@app.route('/project/<int:project_id>')
def project_view(project_id):
    project = Project.query.get_or_404(project_id)
    # Строим дерево
    def build_tree(node):
        return {
            'id': node.id,
            'name': node.name,
            'owner': node.owner or '—',
            'status': node.status,
            'planned': node.planned_hours,
            'actual': node.actual_hours,
            'progress': node.calculate_progress(),
            'children': [build_tree(child) for child in node.children]
        }
    root = WBSNode.query.filter_by(project_id=project_id, parent_id=None).first()
    tree = build_tree(root) if root else None
    return render_template('project.html', project=project, tree=tree)

@app.route('/node/add', methods=['POST'])
def add_node():
    parent_id = request.form.get('parent_id')
    project_id = request.form.get('project_id')
    name = request.form.get('name')
    if name and parent_id and project_id:
        node = WBSNode(
            project_id=int(project_id),
            parent_id=int(parent_id),
            name=name,
            description=request.form.get('description', ''),
            owner=request.form.get('owner', ''),
            planned_hours=float(request.form.get('planned_hours') or 0),
            status=request.form.get('status', 'not_started')
        )
        db.session.add(node)
        db.session.commit()
    return redirect(url_for('project_view', project_id=project_id))

@app.route('/node/<int:node_id>/update', methods=['POST'])
def update_node(node_id):
    node = WBSNode.query.get_or_404(node_id)
    node.actual_hours = float(request.form.get('actual_hours') or 0)
    node.status = request.form.get('status', node.status)
    node.percent_complete = int(request.form.get('percent_complete') or 0)
    node.owner = request.form.get('owner', node.owner)
    db.session.commit()
    return redirect(url_for('project_view', project_id=node.project_id))

@app.before_request
def create_tables():
    db.create_all()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
