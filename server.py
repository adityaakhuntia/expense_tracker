import http.server
import socketserver
import json
import sqlite3
from urllib.parse import parse_qs, urlparse
from datetime import datetime

PORT = 8000

def init_db():
    conn = sqlite3.connect('expenses.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS expenses
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  amount REAL NOT NULL,
                  category TEXT NOT NULL,
                  description TEXT,
                  date TEXT NOT NULL)''')
    conn.commit()
    conn.close()

class ExpenseHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        
        if parsed.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            with open('index.html', 'rb') as f:
                self.wfile.write(f.read())
        
        elif parsed.path == '/api/expenses': 
            conn = sqlite3.connect('expenses.db')
            c = conn.cursor()
            c.execute("SELECT * FROM expenses ORDER BY date DESC, id DESC")
            expenses = [{'id': r[0], 'amount': r[1], 'category': r[2], 
                        'description': r[3], 'date': r[4]} for r in c.fetchall()]
            conn.close()
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(expenses).encode())
        
        elif parsed.path.startswith('/api/stats'):
            query = parse_qs(parsed.query)
            filter_type = query.get('filter', ['all'])[0]
            
            conn = sqlite3.connect('expenses.db')
            c = conn.cursor()
            
            if filter_type == 'month':
                month = datetime.now().strftime('%Y-%m')
                c.execute("SELECT SUM(amount), category FROM expenses WHERE date LIKE ? GROUP BY category", (f"{month}%",))
                c2 = conn.cursor()
                c2.execute("SELECT SUM(amount) FROM expenses WHERE date LIKE ?", (f"{month}%",))
                total = c2.fetchone()[0] or 0
            elif filter_type == 'day':
                today = datetime.now().strftime('%Y-%m-%d')
                c.execute("SELECT SUM(amount), category FROM expenses WHERE date = ? GROUP BY category", (today,))
                c2 = conn.cursor()
                c2.execute("SELECT SUM(amount) FROM expenses WHERE date = ?", (today,))
                total = c2.fetchone()[0] or 0
            else:
                c.execute("SELECT SUM(amount), category FROM expenses GROUP BY category")
                c2 = conn.cursor()
                c2.execute("SELECT SUM(amount) FROM expenses")
                total = c2.fetchone()[0] or 0
            
            categories = {row[1]: row[0] for row in c.fetchall()}
            conn.close()
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'total': total, 'categories': categories}).encode())
        
        elif parsed.path.startswith('/api/download'):
            query = parse_qs(parsed.query)
            filter_type = query.get('filter', ['all'])[0]
            
            conn = sqlite3.connect('expenses.db')
            c = conn.cursor()
            
            if filter_type == 'month':
                month = datetime.now().strftime('%Y-%m')
                c.execute("SELECT * FROM expenses WHERE date LIKE ? ORDER BY date DESC", (f"{month}%",))
                title = f"Monthly Expenses - {datetime.now().strftime('%B %Y')}"
            elif filter_type == 'day':
                today = datetime.now().strftime('%Y-%m-%d')
                c.execute("SELECT * FROM expenses WHERE date = ? ORDER BY date DESC", (today,))
                title = f"Daily Expenses - {datetime.now().strftime('%d %B %Y')}"
            else:
                c.execute("SELECT * FROM expenses ORDER BY date DESC")
                title = "All Expenses"
            
            expenses = c.fetchall()
            conn.close()
            
            report = f"{title}\n"
            report += "="*60 + "\n\n"
            report += f"{'Date':<12} {'Category':<15} {'Description':<20} {'Amount':>10}\n"
            report += "-"*60 + "\n"
            
            total = 0
            for exp in expenses:
                date = exp[4]
                category = exp[2][:15]
                description = (exp[3] or 'N/A')[:20]
                amount = exp[1]
                report += f"{date:<12} {category:<15} {description:<20} Rs.{amount:>8.2f}\n"
                total += amount
            
            report += "-"*60 + "\n"
            report += f"{'Total:':<47} Rs.{total:>8.2f}\n"
            
            self.send_response(200)
            self.send_header('Content-type', 'text/plain')
            self.send_header('Content-Disposition', 'attachment; filename="expenses.txt"')
            self.end_headers()
            self.wfile.write(report.encode('utf-8'))
        
        else:
            super().do_GET()
    
    def do_POST(self):
        if self.path == '/api/add':
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode())
            
            conn = sqlite3.connect('expenses.db')
            c = conn.cursor()
            c.execute("INSERT INTO expenses (amount, category, description, date) VALUES (?, ?, ?, ?)",
                     (data['amount'], data['category'], data['description'], data['date']))
            conn.commit()
            conn.close()
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'success': True}).encode())
    
    def do_DELETE(self):
        if self.path.startswith('/api/delete/'):
            exp_id = int(self.path.split('/')[-1])
            
            conn = sqlite3.connect('expenses.db')
            c = conn.cursor()
            c.execute("DELETE FROM expenses WHERE id = ?", (exp_id,))
            conn.commit()
            conn.close()
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'success': True}).encode())

if __name__ == '__main__':
    init_db()
    with socketserver.TCPServer(("", PORT), ExpenseHandler) as httpd:
        print(f"Server running at http://localhost:{PORT}")
        print("Press Ctrl+C to stop the server")
        httpd.serve_forever()