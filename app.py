from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
import json
import secrets
from datetime import datetime, timedelta

app = Flask(__name__)
CORS(app, origins='*')

# تخزين المستخدمين النشطين
active_users = {}

def generate_token():
    return secrets.token_hex(32)

def cleanup_expired():
    now = datetime.now()
    expired = []
    for token, data in active_users.items():
        if data['expires'] < now:
            expired.append(token)
    for token in expired:
        del active_users[token]

# قوائم المنتجات
fakka_products = [
    "Fakka_2.5_Unite", "Fakka_4.25_Unite", "Fakka_5_Unite", "Fakka_6_NewUnite",
    "Fakka_7_Unite", "Fakka_9_Unite", "Fakka_10_Unite", "Fakka_10_NewUnite",
    "Fakka_10.5_Unite", "Fakka_11.5_Unite", "Fakka_12_Unite", "Fakka_12.5_Unite",
    "Fakka_13_Unite", "Fakka_13.5_Unite", "Fakka_15_Unite", "Fakka_15_NewUnite",
    "Fakka_15.5_Unite", "Fakka_16.5_Unite", "Fakka_17.5_Unite", "Fakka_19.5_NewUnite",
    "Fakka_20_Unite", "Fakka_26_Unite"
]

mared_products = ["Mared_10_Minuts", "Mared_10_Flexs", "Mared_10_Social"]

def get_seamless_from_network():
    """جلب seamlessToken من شبكة المستخدم (عن طريق IP)"""
    url = "http://mobile.vodafone.com.eg/checkSeamless/realms/vf-realm/protocol/openid-connect/auth"
    params = {'client_id': "cash-app"}
    
    headers = {
        'User-Agent': "okhttp/4.12.0",
        'Connection': "Keep-Alive",
        'Accept-Encoding': "gzip",
        'x-agent-operatingsystem': "13",
        'clientId': "AnaVodafoneAndroid",
        'Accept-Language': "ar",
        'x-agent-device': "Xiaomi 21061119AG",
        'x-agent-version': "2025.10.3",
        'x-agent-build': "1050",
        'digitalId': "28RI9U7ISU8SW",
        'device-id': "1df4efae59648ac3"
    }
    
    print("🔄 جاري جلب seamlessToken من الشبكة...")
    response = requests.get(url, params=params, headers=headers, timeout=10)
    
    if response.status_code != 200:
        raise Exception("فشل الحصول على seamlessToken - تأكد من تشغيل البيانات (Mobile Data)")
    
    data = response.json()
    raw_msisdn = data.get('msisdn')
    if raw_msisdn and raw_msisdn.startswith('1'):
        formatted_msisdn = '0' + raw_msisdn
    else:
        formatted_msisdn = raw_msisdn
    
    seamless_token = data.get("seamlessToken")
    return seamless_token, formatted_msisdn

def get_access_token(seamless_token):
    """الحصول على access_token من الـ seamlessToken"""
    url = "https://mobile.vodafone.com.eg/auth/realms/vf-realm/protocol/openid-connect/token"
    payload = {
        'grant_type': "password",
        'client_secret': "b86e30a8-ae29-467a-a71f-65c73f2ff5e3",
        'client_id': "cash-app"
    }
    
    headers = {
        'User-Agent': "okhttp/4.12.0",
        'Accept': "application/json, text/plain, */*",
        'Accept-Encoding': "gzip",
        'silentLogin': "true",
        'CRP': "false",
        'seamlessToken': seamless_token,
        'firstTimeLogin': "true",
        'x-agent-operatingsystem': "13",
        'clientId': "AnaVodafoneAndroid",
        'Accept-Language': "ar",
        'x-agent-device': "Xiaomi 21061119AG",
        'x-agent-version': "2025.10.3",
        'x-agent-build': "1050",
        'digitalId': "",
        'device-id': "1df4efae59648ac3"
    }
    
    response = requests.post(url, data=payload, headers=headers, timeout=10)
    
    if response.status_code != 200:
        raise Exception("فشل الحصول على access_token")
    
    return response.json().get('access_token')

@app.route('/api/get-seamless', methods=['GET', 'OPTIONS'])
def get_seamless():
    """جيب seamlessToken من شبكة المستخدم"""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        seamless_token, phone = get_seamless_from_network()
        return jsonify({
            'success': True,
            'seamlessToken': seamless_token,
            'phone': phone
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/login', methods=['POST', 'OPTIONS'])
def login():
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        data = request.json
        seamless_token = data.get('seamlessToken')
        user_phone = data.get('phone')
        
        if not seamless_token:
            return jsonify({'success': False, 'message': 'فشل الحصول على التوكن'})
        
        print(f"🔄 تسجيل دخول للرقم: {user_phone}")
        
        # الحصول على access_token
        access_token = get_access_token(seamless_token)
        print(f"✅ تم الحصول على access_token")
        
        # تخزين المستخدم
        cleanup_expired()
        user_token = generate_token()
        active_users[user_token] = {
            'phone': user_phone,
            'access_token': access_token,
            'expires': datetime.now() + timedelta(hours=24)
        }
        
        return jsonify({
            'success': True, 
            'message': f'تم تسجيل الدخول بنجاح - مرحباً {user_phone}',
            'token': user_token,
            'user_phone': user_phone
        })
            
    except Exception as e:
        print(f"❌ خطأ: {str(e)}")
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/check', methods=['POST', 'OPTIONS'])
def check_token():
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        token = request.headers.get('Authorization')
        if token and token in active_users:
            cleanup_expired()
            if token in active_users:
                return jsonify({
                    'logged_in': True, 
                    'user_phone': active_users[token]['phone']
                })
        return jsonify({'logged_in': False})
    except:
        return jsonify({'logged_in': False})

@app.route('/api/products', methods=['GET', 'OPTIONS'])
def get_products():
    if request.method == 'OPTIONS':
        return '', 200
    
    token = request.headers.get('Authorization')
    if not token or token not in active_users:
        return jsonify({'success': False, 'message': 'الرجاء تسجيل الدخول أولاً'}), 401
    
    return jsonify({
        'success': True,
        'products': fakka_products + mared_products,
        'fakka_products': fakka_products,
        'mared_products': mared_products
    })

@app.route('/api/send', methods=['POST', 'OPTIONS'])
def send():
    if request.method == 'OPTIONS':
        return '', 200
    
    token = request.headers.get('Authorization')
    if not token or token not in active_users:
        return jsonify({'success': False, 'message': 'الرجاء تسجيل الدخول أولاً'}), 401
    
    try:
        data = request.json
        selected_product = data.get('product')
        receiver = data.get('receiver')
        pin = data.get('pin')
        user_phone = active_users[token]['phone']
        access_token = active_users[token]['access_token']
        
        print(f"\n📱 المستخدم: {user_phone}")
        print(f"🎁 المنتج: {selected_product}")
        print(f"👤 المستلم: {receiver}")
        
        url_order = "https://mobile.vodafone.com.eg/services/dxl/pom/productOrder"
        
        payload_order = {
            "channel": {"name": "MobileApp"},
            "orderItem": [{
                "action": "insert",
                "id": selected_product,
                "product": {
                    "characteristic": [
                        {"name": "PaymentMethod", "value": "VFCash"},
                        {"name": "USE_EMONEY", "value": "False"},
                        {"name": "MerchantCode", "value": "81841829"}
                    ],
                    "id": selected_product,
                    "relatedParty": [
                        {"id": user_phone, "name": "MSISDN", "role": "Subscriber"},
                        {"id": "Receiver", "name": "Receiver", "role": receiver}
                    ]
                },
                "@type": "Fakka_2.5_Unite",
                "eCode": 0
            }],
            "relatedParty": [{"id": pin, "name": "pin", "role": "Requestor"}],
            "@type": "CashFakkaAndMared"
        }
        
        headers_order = {
            'User-Agent': "okhttp/4.12.0",
            'Accept': "application/json",
            'Accept-Encoding': "gzip",
            'api-host': "ProductOrderingManagement",
            'useCase': "CashFakkaAndMared",
            'X-Request-ID': "bb81cbe5-0c77-4673-945e-d2c0de90007a",
            'device-id': "1df4efae59648ac3",
            'api-version': "v2",
            'msisdn': user_phone,
            'Authorization': f"Bearer {access_token}",
            'Accept-Language': "ar",
            'x-agent-operatingsystem': "13",
            'clientId': "AnaVodafoneAndroid",
            'x-agent-device': "Xiaomi 21061119AG",
            'x-agent-version': "2025.10.3",
            'x-agent-build': "1050",
            'digitalId': "",
            'Content-Type': "application/json; charset=UTF-8"
        }
        
        resp = requests.post(url_order, data=json.dumps(payload_order), headers=headers_order, timeout=15)
        
        if resp.status_code == 200 or resp.status_code == 201:
            return jsonify({'success': True, 'message': f'✅ تم شحن {selected_product} إلى {receiver}'})
        else:
            return jsonify({'success': False, 'message': f'❌ فشل: {resp.status_code}'})
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/logout', methods=['POST', 'OPTIONS'])
def logout():
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        token = request.headers.get('Authorization')
        if token and token in active_users:
            del active_users[token]
        return jsonify({'success': True, 'message': 'تم تسجيل الخروج'})
    except:
        return jsonify({'success': True, 'message': 'تم تسجيل الخروج'})

@app.route('/')
def home():
    return jsonify({'status': 'running', 'message': 'OROR API is working'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)