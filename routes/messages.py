import uuid
import os
from flask import Blueprint, request, session, jsonify
from db import get_db_connection

messages_bp = Blueprint('messages', __name__)

UPLOAD_FOLDER = os.path.join('static', 'uploads')
ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png', 'webp', 'gif', 'avif', 'tiff', 'tif', 'bmp', 'pdf'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ────────────────────── Group Permission Helpers ────────────────────
def get_group_creator(cursor, group_id):
    """Return the creator's user id, or None if the group doesn't exist."""
    cursor.execute("SELECT created_by FROM chat_groups WHERE id = %s", (group_id,))
    row = cursor.fetchone()
    if not row:
        return None
    return row['created_by'] if isinstance(row, dict) else row[0]

def get_group_member_ids(cursor, group_id):
    """Return the set of user ids in a group."""
    cursor.execute("SELECT user_id FROM group_members WHERE group_id = %s", (group_id,))
    return {row['user_id'] if isinstance(row, dict) else row[0] for row in cursor.fetchall()}

def is_group_member(cursor, group_id, user_id):
    cursor.execute("SELECT 1 FROM group_members WHERE group_id = %s AND user_id = %s", (group_id, user_id))
    return cursor.fetchone() is not None

@messages_bp.route('/messages/<int:recipient_id>')
def get_message(recipient_id):
    sender_id = session.get('user_id')
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("""
        SELECT sender_id, content, created_at, message_type, status
        FROM messages
        WHERE (sender_id = %s AND receiver_id = %s)
            OR (sender_id = %s AND receiver_id = %s)
        ORDER BY created_at ASC
    """, (sender_id, recipient_id, recipient_id, sender_id))
    messages = cursor.fetchall()
    db.close()

    for msg in messages:
        msg['created_at'] = msg['created_at'].strftime('%Y-%m-%d %H:%M:%S')
    return jsonify({'messages': messages})

@messages_bp.route('/upload', methods=['POST'])
def upload_file():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    if 'file' not in request.files:
        return jsonify({'error': 'No file'}), 400
    
    file = request.files['file']

    if file and allowed_file(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"{uuid.uuid4().hex}.{ext}"
        file.save(os.path.join(UPLOAD_FOLDER, filename))
        url = f"/static/uploads/{filename}"
        return jsonify({'url': url})
    
    return jsonify({'error': 'File type not allowed'}), 400

@messages_bp.route('/delete_chat/<int:contact_id>', methods=['POST'])
def delete_chat(contact_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    sender_id = session['user_id']
    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("""
        DELETE FROM messages
        WHERE (sender_id = %s AND receiver_id = %s) OR (sender_id = %s AND receiver_id = %s)
    """, (sender_id, contact_id, contact_id, sender_id))
    db.commit()
    db.close()
    return jsonify({'success': True})

@messages_bp.route('/status/<int:sender_id>', methods=['POST'])
def status(sender_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    receiver_id = session['user_id']
    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("""
        UPDATE messages SET status = 'read'
        WHERE sender_id = %s AND receiver_id = %s AND status != 'read'
    """, (sender_id, receiver_id))
    db.commit()
    db.close()
    return jsonify({'success': True})

@messages_bp.route('/messages/group/<int:group_id>')
def get_group_messages(group_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Only members can read a group's messages
    if not is_group_member(cursor, group_id, session['user_id']):
        db.close()
        return jsonify({'error': 'You are not a member of this group'}), 403

    cursor.execute("""
        SELECT m.sender_id, u.username AS sender_username, m.content, m.created_at, m.message_type, m.status
        FROM messages m
        JOIN users u ON m.sender_id = u.id
        WHERE m.group_id = %s
        ORDER BY m.created_at ASC
    """, (group_id,))
    messages = cursor.fetchall()
    db.close()

    for msg in messages:
        msg['created_at'] = msg['created_at'].strftime('%Y-%m-%d %H:%M:%S')
    return jsonify({'messages': messages})

@messages_bp.route('/groups/create', methods=['POST'])
def create_group():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.get_json() or {}
    group_name = str(data.get('name', '')).strip()
    raw_member_ids = data.get('members', [])

    if not group_name:
        return jsonify({'error': 'Group name is required'}), 400
    if len(group_name) > 100:
        return jsonify({'error': 'Group name must be 100 characters or fewer'}), 400

    try:
        member_ids = {int(u_id) for u_id in raw_member_ids}
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid member list'}), 400

    creator_id = session['user_id']
    db = get_db_connection()
    cursor = db.cursor()

    try:
        # Only the creator's own contacts can be added, matching the contact list shown in the UI
        if member_ids:
            placeholders = ','.join(['%s'] * len(member_ids))
            cursor.execute(
                f"SELECT contact_user_id FROM contacts WHERE owner_id = %s AND contact_user_id IN ({placeholders})",
                (creator_id, *member_ids),
            )
            allowed = {row[0] for row in cursor.fetchall()}
            if allowed != member_ids:
                return jsonify({'error': 'You can only add your own contacts to a group'}), 400

        cursor.execute("INSERT INTO chat_groups (name, created_by) VALUES (%s, %s)", (group_name, creator_id))
        group_id = cursor.lastrowid

        for u_id in member_ids | {creator_id}:
            cursor.execute("INSERT INTO group_members (group_id, user_id) VALUES (%s, %s)", (group_id, u_id))
        db.commit()
        return jsonify({'success': True, 'group_id': group_id, 'name': group_name})
    except Exception as e:
        db.rollback()
        print(f"Error creating group: {e}")
        return jsonify({'error': 'Could not create the group'}), 500
    finally:
        db.close()

@messages_bp.route('/groups/<int:group_id>/manage_member', methods=['POST'])
def manage_member(group_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.get_json() or {}
    action = data.get('action')

    if action not in ('add', 'kick'):
        return jsonify({'error': 'Action must be add or kick'}), 400
    try:
        target_user_id = int(data.get('user_id'))
    except (TypeError, ValueError):
        return jsonify({'error': 'A numeric user_id is required'}), 400

    user_id = session['user_id']
    db = get_db_connection()
    cursor = db.cursor()

    try:
        creator_id = get_group_creator(cursor, group_id)
        if creator_id is None:
            return jsonify({'error': 'Group not found'}), 404
        # Only the person who created the group can add or remove members
        if creator_id != user_id:
            return jsonify({'error': 'Only the group creator can manage members'}), 403

        members = get_group_member_ids(cursor, group_id)

        if action == 'add':
            if target_user_id in members:
                return jsonify({'error': 'That user is already in the group'}), 400
            cursor.execute("SELECT 1 FROM contacts WHERE owner_id = %s AND contact_user_id = %s", (user_id, target_user_id))
            if not cursor.fetchone():
                return jsonify({'error': 'You can only add your own contacts'}), 400
            cursor.execute("INSERT INTO group_members (group_id, user_id) VALUES (%s, %s)", (group_id, target_user_id))
        else:
            if target_user_id == creator_id:
                return jsonify({'error': 'The creator cannot be removed; delete the group instead'}), 400
            if target_user_id not in members:
                return jsonify({'error': 'That user is not in the group'}), 400
            cursor.execute("DELETE FROM group_members WHERE group_id = %s AND user_id = %s", (group_id, target_user_id))

        db.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.rollback()
        print(f"Error managing group member: {e}")
        return jsonify({'error': 'Could not update the group'}), 500
    finally:
        db.close()

@messages_bp.route('/groups/<int:group_id>/delete', methods=['POST'])
def delete_group(group_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401       
    db = get_db_connection()
    cursor = db.cursor()
    try:
        creator_id = get_group_creator(cursor, group_id)
        if creator_id is None:
            return jsonify({'error': 'Group not found'}), 404
        # Only the person who created the group can delete it
        if creator_id != session['user_id']:
            return jsonify({'error': 'Only the group creator can delete this group'}), 403

        cursor.execute("DELETE FROM group_members WHERE group_id = %s", (group_id,))
        cursor.execute("DELETE FROM messages WHERE group_id = %s", (group_id,))
        cursor.execute("DELETE FROM chat_groups WHERE id = %s", (group_id,))
        db.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.rollback()
        print(f"Error deleting group: {e}")
        return jsonify({'error': 'Could not delete the group'}), 500
    finally:
        db.close()