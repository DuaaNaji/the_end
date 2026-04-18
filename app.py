from flask import Flask, render_template, request, redirect, jsonify, url_for
import mysql.connector
from datetime import date

app = Flask(__name__)

# Unified Database connection (use only this)
conn = mysql.connector.connect(
     host="localhost",
    user="root",
    password="duaa1221",
    database="techstore"
)
cursor = conn.cursor(dictionary=True)

# --------------------------
# Home / Login / Signup / Pages
# --------------------------

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    message = ''
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        account_type = request.form['account_type']

        if account_type == 'customer':
            cursor.execute("SELECT * FROM Customer WHERE Email=%s AND Password=%s", (email, password))
            user = cursor.fetchone()
            if user:
                return render_template('customer.html', name=user['Name'], cid=user['C_ID'])
            else:
                message = 'Login failed. Please check your credentials.'

        elif account_type in ['employee', 'manager']:
            cursor.execute("SELECT * FROM Employee WHERE Email=%s AND Password=%s", (email, password))
            user = cursor.fetchone()
            if user:
                # Route manager to dashboard, employee to employee page
                if account_type == 'manager':
                    if user['Position'].lower() != 'manager':
                        message = 'Login failed. This account is not a manager.'
                    else:
                        return redirect(url_for('dashboard'))
                else:
                    return redirect(url_for('employee_dashboard', name=user['Emp_Name']))

            else:
                message = 'Login failed. Please check your credentials.'

    return render_template('login.html', message=message)

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    message = ''
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        address = request.form['address']
        reg_date = request.form.get('reg_date', '2024-06-01')
        account_type = request.form['account_type']

        # Check if the email already exists
        cursor.execute("SELECT * FROM Customer WHERE Email = %s", (email,))
        existing_user = cursor.fetchone()

        if existing_user:
            message = 'An account with this email already exists. Please use another email.'
            return render_template('signup.html', message=message)

        # Insert into Customer table, excluding Points
        cursor.execute("""
            INSERT INTO Customer (Name, Email, Ph_Address, Reg_Date, Password)
            VALUES (%s, %s, %s, %s, %s)
        """, (name, email, address, reg_date, password))

        conn.commit()
        return redirect(url_for('account_created', name=name))
    
    return render_template('signup.html', message=message)

@app.route('/customer')
def customer_page():
    name = request.args.get('name', 'Valued Customer')
    # Get all product categories you want to display
    cursor.execute("SELECT * FROM Product WHERE P_Category='Phone' AND P_Status='Available'")
    phones = cursor.fetchall()
    cursor.execute("SELECT * FROM Product WHERE P_Category='Laptop' AND P_Status='Available'")
    laptops = cursor.fetchall()
    cursor.execute("SELECT * FROM Product WHERE P_Category='TV' AND P_Status='Available'")
    tvs = cursor.fetchall()
    cursor.execute("SELECT * FROM Product WHERE P_Category='Accessories' AND P_Status='Available'")
    accessories = cursor.fetchall()
    # Add headphones/tablets if needed
    cid = request.args.get('cid')
    return render_template(
        'customer.html',
        name=name,
        phones=phones,
        laptops=laptops,
        tvs=tvs,
        accessories=accessories
    )

# --------------------------
# 🛒 CART PAGE
# --------------------------

@app.route('/cart')
def cart():
    return render_template('cart.html')

# --------------------------
# 🧾 SUBMIT ORDER ENDPOINT
# --------------------------

@app.route('/submit-order', methods=['POST'])
def submit_order():
    import random
    data = request.get_json()
    customer_id = data['customer_id']
    cart_items = data['cart']

    if not customer_id:
        return jsonify({'message': 'Customer ID not provided!'}), 400
    if not cart_items:
        return jsonify({'message': 'Cart is empty!'}), 400

    # 1. Get a random sales employee
    cursor.execute("SELECT Emp_ID FROM Employee WHERE LOWER(Position) LIKE '%sales%'")
    sales_employees = cursor.fetchall()
    emp_id = None
    if sales_employees:
        emp_id = random.choice(sales_employees)['Emp_ID']

    # 2. Create new order
    cursor.execute("SELECT MAX(Or_ID) AS max_id FROM ORDERS")
    max_id = cursor.fetchone()['max_id'] or 0
    order_id = max_id + 1
    cursor.execute("""
        INSERT INTO ORDERS (Or_ID, C_ID, Emp_ID, Order_Status)
        VALUES (%s, %s, %s, 'Pending')
    """, (order_id, customer_id, emp_id))

    # 3. Add items to Order_Line (with check)
    total = 0
    for item in cart_items:
        product_id = int(item['id'])
        quantity = int(item.get('quantity', 1))
        price = float(item['price'])

        # ✅ Check if product is still available
        cursor.execute("SELECT P_Status FROM Product WHERE Product_ID = %s", (product_id,))
        result = cursor.fetchone()
        if not result or result['P_Status'] != 'Available':
            conn.rollback()  # Rollback order creation if something is wrong
            return jsonify({'message': f'Product ID {product_id} is not available.'}), 400

        total += price * quantity

        cursor.execute("""
            INSERT INTO Order_Line (Or_ID, Product_ID, Discount, Unit_Price, Quantity)
            VALUES (%s, %s, 0.0, %s, %s)
        """, (order_id, product_id, price, quantity))

    # 4. Create Invoice
    cursor.execute("SELECT MAX(Inv_ID) AS max_inv FROM Invoice")
    max_inv = cursor.fetchone()['max_inv'] or 0
    invoice_id = max_inv + 1
    cursor.execute("""
        INSERT INTO Invoice (Inv_ID, Or_ID, Order_Date, Total_Amount)
        VALUES (%s, %s, %s, %s)
    """, (invoice_id, order_id, date.today(), total))

    conn.commit()
    return jsonify({'message': 'Order submitted successfully!'})


# --------------------------
@app.route('/account', methods=['GET', 'POST'])
def account():
    cid = request.args.get('cid')  # customer ID from query param
    if not cid:
        return "Customer ID not provided", 400

    if request.method == 'POST':
        # Get updated data from form
        name = request.form['name']
        email = request.form['email']
        address = request.form['address']
        password = request.form['password']

        # Update DB
        cursor.execute("""
            UPDATE Customer 
            SET Name=%s, Email=%s, Ph_Address=%s, Password=%s
            WHERE C_ID=%s
        """, (name, email, address, password, cid))
        conn.commit()

    # Fetch latest data to show
    cursor.execute("SELECT * FROM Customer WHERE C_ID = %s", (cid,))
    customer = cursor.fetchone()

    if not customer:
        return "Customer not found", 404

    return render_template("account.html", customer=customer)

# --------------------------
# Manager Dashboard & Admin Pages
# --------------------------

@app.route('/dashboard')
def dashboard():
    # Total Employees
    cursor.execute("SELECT COUNT(*) AS total_employees FROM Employee")
    total_employees = cursor.fetchone()['total_employees']

    # Total Orders
    cursor.execute("SELECT COUNT(*) AS total_orders FROM ORDERS")
    total_orders = cursor.fetchone()['total_orders']

    # Today's Sales (based on Invoice date)
    cursor.execute("""
        SELECT SUM(OL.Unit_Price * OL.Quantity) AS today_sales
        FROM Order_Line OL
        JOIN ORDERS O ON OL.Or_ID = O.Or_ID
        JOIN Invoice I ON O.Or_ID = I.Or_ID
        WHERE I.Order_Date = CURDATE()
    """)
    today_sales = cursor.fetchone()['today_sales'] or 0

    # Low Stock Products
    cursor.execute("SELECT COUNT(*) AS low_stock FROM Product WHERE P_Stock_Quantity < 5")
    low_stock = cursor.fetchone()['low_stock']

    # Render dashboard page
    return render_template("dashboard.html",
                           total_employees=total_employees,
                           total_orders=total_orders,
                           today_sales=today_sales,
                           low_stock=low_stock)
@app.route('/accountcreated')
def account_created():
    name = request.args.get('name', 'User')  # Retrieves name from URL parameters
    return render_template('accountcreated.html', name=name)

@app.route("/products")
def products():
    search_name = request.args.get("search_name", "")
    search_category = request.args.get("search_category", "")

    def get_products_by_category(category):
        if search_category and search_category != category:
            return []
        if search_name:
            cursor.execute("""
                SELECT P.*, S.Company_Name AS Sup_Name
                FROM Product P
                JOIN Supplier S ON P.Sup_ID = S.Sup_ID
                WHERE P.P_Category = %s AND P.P_Name LIKE %s AND P.P_Status != 'Inactive'

            """, (category, f"%{search_name}%"))
        else:
            cursor.execute("""
                SELECT P.*, S.Company_Name AS Sup_Name
                FROM Product P
                JOIN Supplier S ON P.Sup_ID = S.Sup_ID
                WHERE P.P_Category = %s AND P.P_Status != 'Inactive'

            """, (category,))
        return cursor.fetchall()

    accessories = get_products_by_category('Accessories')
    phones = get_products_by_category('Phone')
    headphones = get_products_by_category('Headphones')
    tvs = get_products_by_category('TV')
    laptops = get_products_by_category('Laptop')

    # Low stock products
    cursor.execute("""
        SELECT P.*, S.Company_Name
        FROM Product P
        JOIN Supplier S ON P.Sup_ID = S.Sup_ID
        WHERE P.P_Stock_Quantity < 5
    """)
    low_stock_products = cursor.fetchall()

    # Top selling
    cursor.execute("""
        SELECT P.P_Name, SUM(OL.Quantity) AS TotalSold
        FROM Order_Line OL
        JOIN Product P ON OL.Product_ID = P.Product_ID
        GROUP BY OL.Product_ID
        ORDER BY TotalSold DESC
        LIMIT 5
    """)
    top_products = cursor.fetchall()

    return render_template("products.html",
                           accessories=accessories,
                           phones=phones,
                           headphones=headphones,
                           tvs=tvs,
                           laptops=laptops,
                           low_stock_products=low_stock_products,
                           top_products=top_products)

@app.route("/employees")
def employees():
    search_query = request.args.get('search', '').strip()
    show_all = request.args.get('show_all') == '1'

    employees = []
    if show_all:
        cursor.execute("""
            SELECT 
                 E.Emp_ID, E.Emp_Name, E.Position, E.Email, E.Password,
                 CASE 
                    WHEN FT.Emp_ID IS NOT NULL THEN 'Full-Time' 
                    WHEN PT.Emp_ID IS NOT NULL THEN 'Part-Time' 
                    ELSE 'Unknown' 
                END AS Emp_Type,
                FT.Salary,
                PT.Hours,
                PT.Price_Of_Hour
            FROM Employee E
            LEFT JOIN Full_Time FT ON E.Emp_ID = FT.Emp_ID
            LEFT JOIN Part_Time PT ON E.Emp_ID = PT.Emp_ID
            WHERE E.Position != 'Manager'
        """)
        employees = cursor.fetchall()

    elif search_query:
        cursor.execute("""
            SELECT 
                 E.Emp_ID, E.Emp_Name, E.Position, E.Email, E.Password,
                 CASE 
                   WHEN FT.Emp_ID IS NOT NULL THEN 'Full-Time' 
                   WHEN PT.Emp_ID IS NOT NULL THEN 'Part-Time' 
                   ELSE 'Unknown' 
                  END AS Emp_Type,
            FT.Salary,
            PT.Hours,
            PT.Price_Of_Hour
            FROM Employee E
            LEFT JOIN Full_Time FT ON E.Emp_ID = FT.Emp_ID
            LEFT JOIN Part_Time PT ON E.Emp_ID = PT.Emp_ID
            WHERE E.Position != 'Manager'
              AND (E.Emp_Name LIKE %s OR E.Email LIKE %s)
        """, (f"%{search_query}%", f"%{search_query}%"))
        employees = cursor.fetchall()

    return render_template("employees.html", employees=employees, search_query=search_query, show_all=show_all)

@app.route("/add_employee", methods=["GET", "POST"])
def add_employee():
    if request.method == "POST":
        name = request.form["name"]
        position = request.form["position"]
        email = request.form["email"]
        password = request.form["password"]
        emp_type = request.form["emp_type"]

        cursor.execute("""
            INSERT INTO Employee (Emp_Name, Position, Email, Password)
            VALUES (%s, %s, %s, %s)
        """, (name, position, email, password))
        conn.commit()

        emp_id = cursor.lastrowid

        if emp_type == "Full-Time":
            salary = request.form["salary"]
            cursor.execute("""
                INSERT INTO Full_Time (Emp_ID, Salary)
                VALUES (%s, %s)
            """, (emp_id, salary))
        elif emp_type == "Part-Time":
            hours = request.form["hours"]
            price = request.form["price"]
            cursor.execute("""
                INSERT INTO Part_Time (Emp_ID, Hours, Price_Of_Hour)
                VALUES (%s, %s, %s)
             """, (emp_id, hours, price))

        conn.commit()
        return redirect(url_for("employees"))

    return render_template("add_employee.html")

@app.route("/edit_employee/<int:emp_id>", methods=["GET", "POST"])
def edit_employee(emp_id):
    if request.method == "POST":
        name = request.form["name"]
        position = request.form["position"]
        email = request.form["email"]
        password = request.form["password"]
        emp_type = request.form["emp_type"]

        try:
            # Update Employee table
            cursor.execute("""
                UPDATE Employee
                SET Emp_Name = %s, Position = %s, Email = %s, Password = %s
                WHERE Emp_ID = %s
            """, (name, position, email, password, emp_id))

            if emp_type == "Full-Time":
                salary = request.form["salary"]
                cursor.execute("""
                    INSERT INTO Full_Time (Emp_ID, Salary)
                    VALUES (%s, %s)
                    ON DUPLICATE KEY UPDATE Salary = VALUES(Salary)
                """, (emp_id, salary))
                cursor.execute("DELETE FROM Part_Time WHERE Emp_ID = %s", (emp_id,))
            elif emp_type == "Part-Time":
                hours = request.form["hours"]
                price = request.form["price"]
                cursor.execute("""
                    INSERT INTO Part_Time (Emp_ID, Hours, Price_Of_Hour)
                    VALUES (%s, %s, %s)
                    ON DUPLICATE KEY UPDATE Hours = VALUES(Hours), Price_Of_Hour = VALUES(Price_Of_Hour)
                """, (emp_id, hours, price))
                cursor.execute("DELETE FROM Full_Time WHERE Emp_ID = %s", (emp_id,))

            conn.commit()
        except mysql.connector.Error as err:
            conn.rollback()
            print("Database error:", err)

        return redirect(url_for("employees"))

    # GET: Load existing employee data
    cursor.execute("""
        SELECT E.*, 
               CASE 
                   WHEN FT.Emp_ID IS NOT NULL THEN 'Full-Time' 
                   WHEN PT.Emp_ID IS NOT NULL THEN 'Part-Time' 
                   ELSE 'Unknown' 
               END AS Emp_Type,
               FT.Salary,
               PT.Hours,
               PT.Price_Of_Hour
        FROM Employee E
        LEFT JOIN Full_Time FT ON E.Emp_ID = FT.Emp_ID
        LEFT JOIN Part_Time PT ON E.Emp_ID = PT.Emp_ID
        WHERE E.Emp_ID = %s
    """, (emp_id,))
    employee = cursor.fetchone()

    return render_template("edit_employee.html", employee=employee)

@app.route("/delete_employee/<int:emp_id>")
def delete_employee(emp_id):
    cursor.execute("DELETE FROM Employee WHERE Emp_ID = %s", (emp_id,))
    conn.commit()
    return redirect(url_for("employees"))

@app.route("/add_product", methods=["GET", "POST"])
def add_product():
    cursor.execute("SELECT Sup_ID, Company_Name FROM Supplier")
    suppliers = cursor.fetchall()

    if request.method == "POST":
        name = request.form["name"]
        p_type = request.form["type"]
        stock = int(request.form["stock"])
        price = float(request.form["price"])
        entry_date = request.form["entry_date"]
        status = request.form["status"]
        sup_id = int(request.form["sup_id"])
        category = request.form["category"]

        field1 = request.form.get("field1")
        field2 = request.form.get("field2")
        field3 = request.form.get("field3")
        field4 = request.form.get("field4")

        cursor.execute("""
            INSERT INTO Product (P_Name, P_Type, P_Stock_Quantity, P_Price, P_Entry_Date, P_Status, Sup_ID, P_Category)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (name, p_type, stock, price, entry_date, status, sup_id, category))
        conn.commit()

        product_id = cursor.lastrowid

        if p_type.lower() == "accessories":
            cursor.execute("""
                INSERT INTO Accessories (Product_ID, Compatible_With, Accessory_Type)
                VALUES (%s, %s, %s)
            """, (product_id, field1, field2))
        elif p_type.lower() == "phone":
            cursor.execute("""
                INSERT INTO Phone (Product_ID, Screen_Size, OS, Battery_Life, Storage)
                VALUES (%s, %s, %s, %s, %s)
            """, (product_id, field1, field2, field3, field4))
        elif p_type.lower() == "headphones":
            cursor.execute("""
                INSERT INTO Headphones (Product_ID, Wireless, Noise_Cancellation, Call_Duration)
                VALUES (%s, %s, %s, %s)
            """, (product_id, field1 == '1', field2 == '1', field3))
        elif p_type.lower() == "tv":
            cursor.execute("""
                INSERT INTO TV (Product_ID, Screen_Type, Smart_TV, Screen_Size)
                VALUES (%s, %s, %s, %s)
            """, (product_id, field1, field2 == '1', field3))
        elif p_type.lower() == "laptop":
            cursor.execute("""
                INSERT INTO Laptop (Product_ID, RAM_Size, Processer, Storage_Type)
                VALUES (%s, %s, %s, %s)
            """, (product_id, field1, field2, field3))

        conn.commit()
        return redirect(url_for("products"))

    return render_template("add_product.html", suppliers=suppliers)

@app.route("/edit_product/<int:product_id>", methods=["GET", "POST"])
def edit_product(product_id):
    source = request.args.get("source", "manager")  # default is manager

    if request.method == "POST":
        name = request.form["name"]
        stock = int(request.form["stock"])
        price = float(request.form["price"])
        status = request.form["status"]

        cursor.execute("""
            UPDATE Product
            SET P_Name = %s, P_Stock_Quantity = %s, P_Price = %s, P_Status = %s
            WHERE Product_ID = %s
        """, (name, stock, price, status, product_id))

        conn.commit()

        # Redirect based on source
        if source == "employee":
            return redirect(url_for("emp_products"))
        else:
            return redirect(url_for("products"))

    cursor.execute("SELECT * FROM Product WHERE Product_ID = %s", (product_id,))
    product = cursor.fetchone()

    return render_template("edit_product.html", product=product, source=source)


@app.route("/delete_product/<int:product_id>")
def delete_product(product_id):
    # حذف من الجداول الفرعية فقط إن لم يكن مرتبط بأوامر شراء
    for table in ["Accessories", "Phone", "Headphones", "TV", "Laptop"]:
        cursor.execute(f"DELETE FROM {table} WHERE Product_ID = %s", (product_id,))

    # تعديل حالة المنتج بدلاً من حذفه من الجدول الرئيسي
    cursor.execute("UPDATE Product SET P_Status = 'Inactive' WHERE Product_ID = %s", (product_id,))
    
    conn.commit()
    return redirect(url_for("products"))

@app.route('/orders')
def view_orders():
    
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT 
            O.Or_ID,
            CONCAT(C.Name) AS CustomerName,
            CONCAT(E.Emp_Name) AS EmployeeName,
            O.Order_Status
        FROM ORDERS O
        JOIN Customer C ON O.C_ID = C.C_ID
        JOIN Employee E ON O.Emp_ID = E.Emp_ID
    """)
    orders = cursor.fetchall()


    return render_template('orders.html', orders=orders)


@app.route('/order_details/<int:order_id>')
def order_details(order_id):
    cursor.execute("""
        SELECT o.Or_ID, o.Order_Status, i.Order_Date, 
               c.Name AS CustomerName, 
               e.Emp_Name AS EmployeeName
        FROM Orders o
        JOIN Customer c ON o.C_ID = c.C_ID
        JOIN Employee e ON o.Emp_ID = e.Emp_ID
        JOIN Invoice i ON o.Or_ID = i.Or_ID
        WHERE o.Or_ID = %s
    """, (order_id,))
    
    order = cursor.fetchone()

    cursor.fetchall()  # تفريغ باقي النتائج (احتياطيًا حتى لو مش ضروري بعد fetchone)

    cursor.execute("""
        SELECT ol.Product_ID, p.P_Name, ol.Quantity, ol.Unit_Price
        FROM Order_Line ol
        JOIN Product p ON ol.Product_ID = p.Product_ID
        WHERE ol.Or_ID = %s
    """, (order_id,))
    order_items = cursor.fetchall()

    return render_template("order_details.html", order=order, items=order_items)


@app.route('/manage_sales')
def manage_sales():
    cursor = conn.cursor()

    # Total revenue
    cursor.execute("SELECT SUM(Total_Amount) FROM Invoice")
    total_sales = cursor.fetchone()[0] or 0

    # Daily revenue
    cursor.execute("""
        SELECT Order_Date, SUM(Total_Amount) AS DailyRevenue
        FROM Invoice
        GROUP BY Order_Date
        ORDER BY Order_Date DESC
    """)
    daily_sales = cursor.fetchall()

    # Monthly revenue
    cursor.execute("""
        SELECT DATE_FORMAT(Order_Date, '%Y-%m') AS Month, SUM(Total_Amount) AS MonthlyRevenue
        FROM Invoice
        GROUP BY Month
        ORDER BY Month DESC
    """)
    monthly_sales = cursor.fetchall()

    return render_template(
        'manage_sales.html',
        total_sales=total_sales,
        daily_sales=daily_sales,
        monthly_sales=monthly_sales
    )
@app.route('/employee_dashboard')
def employee_dashboard():
    # Total Orders
    cursor.execute("SELECT COUNT(*) AS total_orders FROM ORDERS")
    total_orders = cursor.fetchone()['total_orders']

    # Today's Sales (based on Invoice date)
    cursor.execute("""
        SELECT SUM(OL.Unit_Price * OL.Quantity) AS today_sales
        FROM Order_Line OL
        JOIN ORDERS O ON OL.Or_ID = O.Or_ID
        JOIN Invoice I ON O.Or_ID = I.Or_ID
        WHERE I.Order_Date = CURDATE()
    """)
    today_sales = cursor.fetchone()['today_sales'] or 0

    # Low Stock Products
    cursor.execute("SELECT COUNT(*) AS low_stock FROM Product WHERE P_Stock_Quantity < 5")
    low_stock = cursor.fetchone()['low_stock']

    # Optional employee name (from request argument)
    name = request.args.get('name', 'Employee')

    # Render employee dashboard
    return render_template("employee_dashboard.html",
                           total_orders=total_orders,
                           today_sales=today_sales,
                           low_stock=low_stock,
                           name=name)
@app.route('/returned_products')
def returned_products():
    cursor = conn.cursor(dictionary=True)

    query = """
    SELECT 
        RP.Ret_ID,
        P.P_Name,
        RP.Ret_Date,
        RP.Reason,
        S.Company_Name AS Supplier_Name,
        C.Name AS Customer_Name
    FROM Returned_Product RP
    JOIN Product P ON RP.Prod_ID = P.Product_ID
    JOIN Supplier S ON P.Sup_ID = S.Sup_ID
    JOIN ORDERS O ON RP.Or_ID = O.Or_ID
    JOIN Customer C ON O.C_ID = C.C_ID
    """

    cursor.execute(query)
    returned_list = cursor.fetchall()
    cursor.close()

    return render_template('returned_products.html', returned_list=returned_list)

@app.route('/emp_products')
def emp_products():
    search_name = request.args.get("search_name", "")
    search_category = request.args.get("search_category", "")

    def get_products_by_category(category):
        if search_category and search_category != category:
            return []
        if search_name:
            cursor.execute("""
                SELECT P.*, S.Company_Name AS Sup_Name
                FROM Product P
                JOIN Supplier S ON P.Sup_ID = S.Sup_ID
                WHERE P.P_Category = %s AND P.P_Name LIKE %s AND P.P_Status != 'Inactive'

            """, (category, f"%{search_name}%"))
        else:
            cursor.execute("""
                SELECT P.*, S.Company_Name AS Sup_Name
                FROM Product P
                JOIN Supplier S ON P.Sup_ID = S.Sup_ID
                WHERE P.P_Category = %s AND P.P_Status != 'Inactive'

            """, (category,))
        return cursor.fetchall()

    accessories = get_products_by_category('Accessories')
    phones = get_products_by_category('Phone')
    headphones = get_products_by_category('Headphones')
    tvs = get_products_by_category('TV')
    laptops = get_products_by_category('Laptop')

    # المنتجات منخفضة المخزون
    cursor.execute("""
        SELECT P.*, S.Company_Name AS Sup_Name
        FROM Product P
        JOIN Supplier S ON P.Sup_ID = S.Sup_ID
        WHERE P.P_Stock_Quantity < 5
    """)
    low_stock_products = cursor.fetchall()

    # المنتجات الأكثر مبيعًا
    cursor.execute("""
        SELECT P.P_Name, SUM(OL.Quantity) AS TotalSold
        FROM Order_Line OL
        JOIN Product P ON OL.Product_ID = P.Product_ID
        GROUP BY OL.Product_ID
        ORDER BY TotalSold DESC
        LIMIT 5
    """)
    top_products = cursor.fetchall()

    return render_template("emp_products.html",
                           accessories=accessories,
                           phones=phones,
                           headphones=headphones,
                           tvs=tvs,
                           laptops=laptops,
                           low_stock_products=low_stock_products,
                           top_products=top_products)
@app.route('/emp_manage_sales')
def emp_manage_sales():
    # إجمالي المبيعات
    cursor.execute("SELECT SUM(Total_Amount) AS total_sales FROM Invoice")
    total_sales = cursor.fetchone()['total_sales'] or 0

    # مبيعات اليوم
    cursor.execute("""
        SELECT SUM(Total_Amount) AS today_sales
        FROM Invoice
        WHERE Order_Date = CURDATE()
    """)
    today_sales = cursor.fetchone()['today_sales'] or 0

    # المبيعات اليومية
    cursor.execute("""
        SELECT Order_Date, SUM(Total_Amount) AS DailyRevenue
        FROM Invoice
        GROUP BY Order_Date
        ORDER BY Order_Date DESC
    """)
    daily_sales = cursor.fetchall()

    # المبيعات الشهرية
    cursor.execute("""
        SELECT DATE_FORMAT(Order_Date, '%Y-%m') AS Month, SUM(Total_Amount) AS MonthlyRevenue
        FROM Invoice
        GROUP BY Month
        ORDER BY Month DESC
    """)
    monthly_sales = cursor.fetchall()

    # أفضل المنتجات مبيعًا (لو بدك تعرضهم هون كمان)
    cursor.execute("""
        SELECT P.P_Name, SUM(OL.Quantity) AS TotalSold
        FROM Order_Line OL
        JOIN Product P ON OL.Product_ID = P.Product_ID
        GROUP BY OL.Product_ID
        ORDER BY TotalSold DESC
        LIMIT 5
    """)
    top_products = cursor.fetchall()

    return render_template('emp_manage_sales.html',
                           total_sales=total_sales,
                           today_sales=today_sales,
                           daily_sales=daily_sales,
                           monthly_sales=monthly_sales,
                           top_products=top_products)


@app.route("/edit_order/<int:order_id>", methods=["GET", "POST"])
def edit_order(order_id):
    
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        order_status = request.form["order_status"]
        payment_status = request.form["payment_status"]
        payment_method = request.form["payment_method"]

        cursor.execute("UPDATE ORDERS SET Order_Status = %s WHERE Or_ID = %s", (order_status, order_id))
        cursor.execute("UPDATE Payment SET Status = %s, Method = %s WHERE Or_ID = %s", (payment_status, payment_method, order_id))

        conn.commit()
        cursor.close()
        conn.close()
        return redirect(url_for("order_details", order_id=order_id))

    cursor.execute("""
        SELECT O.Or_ID, C.Name AS Customer_Name, E.Emp_Name AS Employee_Name,
               O.Order_Status, P.Status AS Payment_Status, P.Method AS Payment_Method,
               I.Order_Date, I.Total_Amount
        FROM ORDERS O
        JOIN Customer C ON O.C_ID = C.C_ID
        JOIN Employee E ON O.Emp_ID = E.Emp_ID
        LEFT JOIN Payment P ON O.Or_ID = P.Or_ID
        LEFT JOIN Invoice I ON O.Or_ID = I.Or_ID
        WHERE O.Or_ID = %s
    """, (order_id,))
    order = cursor.fetchone()

    cursor.close()
    conn.close()
    return render_template("edit_order.html", order=order)



# --------------------------
# RUN APP
# --------------------------
if __name__ == '__main__':
    app.run(debug=True)