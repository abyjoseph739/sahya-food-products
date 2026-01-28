# in myapp/views.py


from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password
from django.http import HttpResponse, Http404, JsonResponse  # <-- Add JsonResponse here
from django.db.models import Q
from functools import reduce
import re
from django.core.validators import validate_email
from django.core.exceptions import ValidationError



# ... rest of your code ...

# ReportLab imports for PDF generation
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors

# Models
from .models import Product, Category, Cart, CartItem, Order, OrderItem, Review, Profile

# Forms
from .forms import UserRegisterForm, ReviewForm


# ==================== HOME & PRODUCT VIEWS ====================

def index(request):
    return render(request, 'register.html')


def home(request):
    selected_category = request.GET.get('category')
    
    if selected_category and selected_category != 'all':
        products = Product.objects.filter(category__name=selected_category)
    else:
        products = Product.objects.all()
    categories = Category.objects.all()

    return render(request, 'home.html', {
        'products': products,
        'categories': categories,
        'selected_category': selected_category,
    })


def product(request, pk):
    product = Product.objects.filter(id=pk).first()

    if not product:
        return redirect('product_list')  # Assuming you have a product_list view
    
    reviews = Review.objects.filter(product=product)

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.product = product 
            review.user = request.user 
            review.save()
            return redirect('product', pk=product.id)  
    else:
        form = ReviewForm()

    return render(request, 'product.html', {
        'product': product,
        'reviews': reviews,
        'form': form,  
    })


def product_detail(request, product_id):
    try:
        product = Product.objects.get(id=product_id)
        reviews = Review.objects.filter(product=product)
    except Product.DoesNotExist:
        raise Http404("Product not found.")

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.user = request.user
            review.product = product
            review.save()
            return redirect('product_detail', product_id=product.id)
    else:
        form = ReviewForm()

    return render(request, 'product.html', {
        'product': product,
        'reviews': reviews,
        'form': form
    })


def search(request):
    query = request.GET.get('query', '')
    products = []
    similar_products = []

    if query:
        # Use the exact same approach as home view
        products = Product.objects.filter(name__icontains=query)

    return render(request, 'search_results.html', {
        'query': query,
        'products': products,
        'similar_products': similar_products
    })


# ==================== AUTHENTICATION VIEWS ====================

def register(request):
    if request.method == 'POST':
        # Use get to avoid KeyError and allow repopulating the form on error
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        phone_number = request.POST.get('phone_number', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        # Keep entered values to repopulate the form if validation fails
        form_values = {
            'first_name': first_name,
            'last_name': last_name,
            'username': username,
            'email': email,
            'phone_number': phone_number,
        }
        # Collect field-specific errors so we can show them under each field
        errors = {}

        # Basic presence validation
        if not first_name:
            errors['first_name'] = 'First name is required.'
        # Alphabet-only validation for first_name (allow spaces for multi-word names)
        elif not re.match(r'^[A-Za-z\s]+$', first_name):
            errors['first_name'] = 'First name must contain only alphabetic characters and spaces.'

        if not last_name:
            errors['last_name'] = 'Last name is required.'
        # Alphabet-only validation for last_name
        elif not re.match(r'^[A-Za-z\s]+$', last_name):
            errors['last_name'] = 'Last name must contain only alphabetic characters and spaces.'

        if not username:
            errors['username'] = 'Username is required.'

        if not email:
            errors['email'] = 'Email is required.'

        # Phone is optional in some contexts but user requested required on signup
        if not phone_number:
            errors['phone_number'] = 'Phone number is required.'
        else:
            # Normalize: remove spaces and hyphens
            normalized_phone = re.sub(r"[^0-9]", "", phone_number)
            if len(normalized_phone) != 10:
                errors['phone_number'] = 'Phone number must be exactly 10 digits.'
            else:
                phone_number = normalized_phone

        # Email format validation
        if email:
            try:
                validate_email(email)
            except ValidationError:
                errors['email'] = 'Enter a valid email address.'

        # Username rules: 3-30 chars, alphanumeric + _ - .
        if username and not re.match(r'^[A-Za-z0-9_.-]{3,30}$', username):
            errors.setdefault('username', 'Username must be 3-30 characters and contain only letters, numbers, underscores, dots or hyphens.')

        if password != confirm_password:
            # Show mismatch specifically under confirm_password field
            errors['confirm_password'] = 'Passwords do not match.'

        # Password complexity: min 8 chars, at least 2 digits, at least one uppercase and one lowercase
        if password:
            if len(password) < 8:
                errors.setdefault('password', 'Password must be at least 8 characters long.')
            if len(re.findall(r'\d', password)) < 2:
                # append or set
                prev = errors.get('password')
                if prev:
                    errors['password'] = prev + ' Password must contain at least 2 digits.'
                else:
                    errors['password'] = 'Password must contain at least 2 digits.'
            if not re.search(r'[A-Z]', password) or not re.search(r'[a-z]', password):
                prev = errors.get('password')
                extra = ' Password must contain both uppercase and lowercase letters.'
                if prev:
                    errors['password'] = prev + extra
                else:
                    errors['password'] = extra.strip()

        # Check uniqueness
        if username and User.objects.filter(username=username).exists():
            errors['username'] = 'Username is already taken.'

        if email and User.objects.filter(email=email).exists():
            errors['email'] = 'Email is already taken.'

        # Check phone uniqueness against Profile (if normalized phone available)
        if phone_number and hasattr(Profile, 'objects'):
            if Profile.objects.filter(phone_number=phone_number).exists():
                errors['phone_number'] = 'Phone number already exists.'

        # If there are any errors, re-render with field errors + values
        if errors:
            # Keep the top-level messages block for non-field errors if you want, but
            # we're returning field-specific errors to show under inputs.
            context = {**form_values, 'errors': errors}
            return render(request, 'register.html', context)

        user = User.objects.create_user(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email,
            password=password
        )
        user.save()

        # Save phone number to user's profile if available
        try:
            profile = user.profile
            profile.phone_number = phone_number
            profile.save()
        except Exception:
            # If profile not auto-created for some reason, create one
            try:
                Profile.objects.create(user=user, phone_number=phone_number)
            except Exception:
                # Ignore profile save errors but could log
                pass

        messages.success(request, 'Registration successful! You can now log in.')
        return redirect('login')  

    return render(request, 'register.html')


def login_view(request):
    next_url = request.GET.get('next')
    
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        
        if username == 'SAHYA FOOD PRODUCT' and password == 'SAHYA FOOD PRODUCT':
            try:
                user = authenticate(request, username=username, password=password)
                if user is not None and user.is_staff:
                    login(request, user)
                    messages.success(request, "Login successful!")
                    return redirect('/admin/')
                else:
                    user = User.objects.get(username=username)
                    if user.check_password(password):
                        login(request, user)
                        messages.success(request, "Login successful!")
                        return redirect('/admin/')
                    else:
                        messages.error(request, "Incorrect username or password")
            except User.DoesNotExist:
                messages.error(request, "Incorrect username or password")
        else:
            user = authenticate(request, username=username, password=password)

            if user is not None:
                login(request, user)
                messages.success(request, "Login successful!")

                if user.is_staff:
                    return redirect('/admin/')
                else:
                    return redirect(next_url) if next_url else redirect('home')
            else:
                messages.error(request, "Incorrect username or password")

    return render(request, 'login.html', {'next': next_url})


def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('login')


def forgot_password(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        phone_number = request.POST.get('phone_number')
        email = request.POST.get('email')

        try:
            user = User.objects.get(username=username, email=email)
            if user.profile.phone_number == phone_number:
                request.session['reset_user_id'] = user.id
                return redirect('reset_password')
            else:
                messages.error(request, "Incorrect entered datas. Please try again.")
        except User.DoesNotExist:
            messages.error(request, "Incorrect entered datas. Please try again.")
    
    return render(request, 'forgot_password.html')


def reset_password(request):
    user_id = request.session.get('reset_user_id')
    if not user_id:
        messages.error(request, "Session expired. Please try again.")
        return redirect('forgot_password')

    if request.method == 'POST':
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if new_password == confirm_password:
            try:
                user = User.objects.get(id=user_id)
                user.password = make_password(new_password)
                user.save()
                
                update_session_auth_hash(request, user)
                messages.success(request, "Password reset successfully. Please log in.")
                del request.session['reset_user_id']
                return redirect('login')
            except User.DoesNotExist:
                messages.error(request, "User not found.")
        else:
            messages.error(request, "Passwords do not match.")
    
    return render(request, 'reset_password.html')

# ==================== CART VIEWS ====================

@login_required
def buy_now(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    # Get or create the user's current active cart
    cart, created = Cart.objects.get_or_create(user=request.user, completed=False)

    # Clear any existing items in the cart to handle "buy now" as a single-item purchase
    cart.items.all().delete()

    # Add the single product to the cart with a quantity of 1
    cart_item, created = CartItem.objects.get_or_create(cart=cart, product=product)
    cart_item.quantity = 1
    cart_item.save()
    
    # Redirect directly to the checkout page
    return redirect('checkout')

# In myapp/views.py

@login_required
def checkout(request):
    # Get the user's current active cart
    cart = Cart.objects.filter(user=request.user, completed=False).first()
    
    # If the cart is empty, redirect them away from checkout
    if not cart or not cart.items.exists():
        messages.warning(request, "Your cart is empty. Please add items before checking out.")
        return redirect('home')

    # Prepare data for the template
    cart_items = cart.items.all()
    total_price = 0
    # Create a new list of dictionaries to hold item data and its total
    cart_items_with_total = []

    for item in cart_items:
        # Calculate the subtotal for each item
        item_total = item.quantity * item.product.price
        cart_items_with_total.append({
            'item': item,
            'item_total': item_total,
        })
        total_price += item_total

    # Pass the correctly structured data to the template
    return render(request, 'checkout.html', {
        'cart_items_with_total': cart_items_with_total,
        'total_price': total_price,
    })




@login_required
def password_profile_reset(request):
    if request.method == 'POST':
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if new_password and new_password == confirm_password:
            user = request.user
            user.set_password(new_password)
            user.save()

            update_session_auth_hash(request, user)
            messages.success(request, "Your password has been updated successfully.")
            return redirect('profile')
        else:
            messages.error(request, "Passwords do not match. Please try again.")

    return render(request, 'password_profile_reset.html')


# ==================== PROFILE VIEW ====================

@login_required
def profile(request):
    if request.method == 'POST':
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        phone_number = request.POST.get('phone_number')
        address = request.POST.get('address')

        user = request.user
        user.first_name = first_name
        user.last_name = last_name
        user.save()

        profile = user.profile
        profile.phone_number = phone_number
        profile.address = address
        profile.save()

        messages.success(request, 'Your profile has been updated successfully!')
        return redirect('home')

    return render(request, 'profile.html')


# ==================== CART VIEWS ====================



# in myapp/views.py


@login_required(login_url='/login/')
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    
    if request.method == 'POST':
        cart, created = Cart.objects.get_or_create(user=request.user, completed=False)
        cart_item, item_created = CartItem.objects.get_or_create(cart=cart, product=product)

        if item_created:
            cart_item.quantity = 1
            cart_item.save()
            return JsonResponse({'success': True, 'message': f'"{product.name}" added to your cart.', 'product_name': product.name, 'product_image': product.image.url, 'product_price': product.price})
        else:
            if cart_item.quantity < product.stock:
                cart_item.quantity += 1
                cart_item.save()
                return JsonResponse({'success': True, 'message': f'"{product.name}" quantity updated in your cart.', 'product_name': product.name, 'product_image': product.image.url, 'product_price': product.price})
            else:
                return JsonResponse({'success': False, 'message': f'Cannot add more than {product.stock} of "{product.name}".'})

    # Handle non-POST requests or other cases
    return JsonResponse({'success': False, 'message': 'Invalid request.'})


@login_required
def view_cart(request):
    cart = Cart.objects.filter(user=request.user, completed=False).first()
    
    if not cart:
        return render(request, 'cart.html', {'message': "Your cart is empty."})

    cart_items = cart.items.all()
    total_price = 0
    
    cart_items_with_total = []
    for item in cart_items:
        item_total = item.quantity * item.product.price
        cart_items_with_total.append({
            'item': item,
            'item_total': item_total
        })
        total_price += item_total

    return render(request, 'cart.html', {
        'cart_items_with_total': cart_items_with_total,
        'total_price': total_price
    })




@login_required
def update_cart_item(request, product_id):
    if request.method == "POST":
        quantity = int(request.POST.get("quantity", 1))
        cart = Cart.objects.filter(user=request.user, completed=False).first()

        if not cart:
            messages.info(request, "Your cart is empty.")
            return redirect('home')

        cart_item = CartItem.objects.filter(cart=cart, product_id=product_id).first()

        if cart_item:
            product = cart_item.product
            if quantity <= 0:
                cart_item.delete()
                messages.success(request, f"{product.name} removed from your cart.")
            elif quantity <= product.stock:
                cart_item.quantity = quantity
                cart_item.save()
                messages.success(request, f"Quantity of {product.name} updated to {quantity}.")
            else:
                messages.warning(request, f"Cannot add more than {product.stock} of {product.name}.")
        else:
            messages.warning(request, "Product not found in your cart.")

    # Redirect to the checkout page instead of the cart page
    return redirect('checkout')


@login_required
def delete_cart_item(request, product_id):
    cart = Cart.objects.filter(user=request.user, completed=False).first()

    if not cart:
        messages.info(request, "Your cart is empty.")
        return redirect('home')

    cart_item = CartItem.objects.filter(cart=cart, product_id=product_id).first()

    if cart_item:
        cart_item.delete()
        messages.success(request, f"{cart_item.product.name} has been removed from your cart.")
    else:
        messages.warning(request, "Product not found in your cart.")

    return redirect('view_cart')


# ==================== ORDER VIEWS ====================

@login_required
def confirm_order(request):
    cart = Cart.objects.filter(user=request.user, completed=False).first()

    if not cart or not cart.items.exists():
        messages.warning(request, "Your cart is empty.")
        return redirect('view_cart')

    for item in cart.items.all():
        if item.quantity > item.product.stock:
            messages.error(
                request,
                f"Insufficient stock for {item.product.name}. Available stock: {item.product.stock}."
            )
            return redirect('view_cart')

    total_price = sum(item.quantity * item.product.price for item in cart.items.all())
    address = request.user.profile.address if hasattr(request.user, 'profile') and request.user.profile.address else None

    if not address:
        messages.error(request, "Address is required to place an order.")
        return redirect('profile')

    order = Order.objects.create(user=request.user, total_price=total_price, address=address)

    for item in cart.items.all():
        OrderItem.objects.create(order=order, product=item.product, quantity=item.quantity, price=item.product.price)
        item.product.stock -= item.quantity
        item.product.save()

    cart.completed = True
    cart.save()

    messages.success(request, "Order has been successfully placed!")
    return redirect('order_details', order_id=order.id)


@login_required
def order_details(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    items = order.items.all()
    total_amount = sum(item.price * item.quantity for item in items)
    profile = request.user.profile

    return render(request, 'order_detail.html', {
        'order': order,
        'items': items,
        'total_amount': total_amount,
        'profile': profile,
    })


@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')

    order_details = []
    for order in orders:
        items = order.items.all()
        item_details = []
        order_total_price = 0
        
        for item in items:
            item_total = item.price * item.quantity
            item_details.append({
                'name': item.product.name,
                'quantity': item.quantity,
                'price': item.price,
                'total_price': item_total
            })
            order_total_price += item_total
        
        order_details.append({
            'order_id': order.id,
            'total_price': order_total_price,
            'order_date': order.created_at,
            'status': order.status,
            'items': item_details
        })

    return render(request, 'order_history.html', {'order_details': order_details})


# ==================== PAYMENT VIEWS ====================

@login_required
def process_payment(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    if request.method == 'POST':
        payment_method = request.POST.get('payment_method', 'Credit Card')
        
        # Store payment method in session
        request.session['payment_method'] = payment_method
        
        # Update order status
        order.status = 'Confirmed'
        order.save()
        
        # Redirect to success page
        return redirect('order_success', order_id=order.id)
    
    return render(request, 'process_payment.html', {
        'order': order,
    })


@login_required
def order_success(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    # Get payment method from session
    payment_method = request.session.get('payment_method', 'Credit Card')
    
    # Calculate item subtotals
    items_with_subtotal = []
    for item in order.items.all():
        items_with_subtotal.append({
            'product_name': item.product.name,
            'quantity': item.quantity,
            'price': item.price,
            'subtotal': item.quantity * item.price
        })
    
    # Clear the payment method from session
    if 'payment_method' in request.session:
        del request.session['payment_method']
    
    return render(request, 'order_success.html', {
        'order': order,
        'payment_method': payment_method,
        'items_with_subtotal': items_with_subtotal,
    })
    

# ==================== REVIEW VIEWS ====================

@login_required
def delete_review(request, review_id):
    review = get_object_or_404(Review, id=review_id)
    if review.user == request.user:
        review.delete()
        return redirect('product_detail', product_id=review.product.id)
    else:
        return redirect('product_detail', product_id=review.product.id)


@login_required
def submit_review(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(user=request.user)
            return redirect('product_detail', product_id=product.id)
    else:
        form = ReviewForm()

    return render(request, 'product_detail.html', {'form': form, 'product': product})


# ==================== INVOICE GENERATION ====================

def sanitize_text(text):
    return re.sub(r'[^\x00-\x7F]+', '', text)


def download_invoice(request, order_id):
    order = Order.objects.get(id=order_id)

    customer_name = sanitize_text(f"{order.user.first_name} {order.user.last_name}")
    order_address = sanitize_text(order.address)
    order_status = sanitize_text(order.status)

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="Invoice_Order_{order_id}.pdf"'

    p = canvas.Canvas(response, pagesize=A4)
    width, height = A4

    # Header
    p.setFont("Helvetica-Bold", 26)
    p.setFillColor(colors.black)
    p.drawCentredString(width / 2, height - 50, "SAHYA FOOD PRODUCT")

    # Invoice title
    p.setFont("Helvetica-Bold", 20)
    p.drawCentredString(width / 2, height - 90, "Invoice")

    # Order Details
    p.setFont("Helvetica", 12)
    y_position = height - 130
    details = [
        f"Order ID: {order.id}",
        f"Customer Name: {customer_name}",
        f"Order Date: {order.created_at.strftime('%Y-%m-%d')}",
        f"Total Price: ${order.total_price:.2f}",
        f"Status: {order_status}"
    ]
    for detail in details:
        p.drawString(100, y_position, detail)
        y_position -= 20

    # Shipping Address
    p.setFont("Helvetica-Bold", 14)
    p.drawString(100, y_position - 20, "Shipping Address:")
    p.setFont("Helvetica", 12)
    y_position -= 40
    p.drawString(120, y_position, order_address)

    # Order Items
    y_position -= 40
    p.setFont("Helvetica-Bold", 14)
    p.drawString(100, y_position, "Items:")
    p.setFont("Helvetica", 12)
    y_position -= 20
    for item in order.items.all():
        item_name = sanitize_text(item.product.name)
        item_text = f"{item.quantity} x {item_name} - ${item.price:.2f} each"
        p.drawString(120, y_position, item_text)
        y_position -= 20

    # Footer
    p.setFont("Helvetica-Oblique", 12)
    p.drawCentredString(width / 2, 40, "Thank you for choosing us.")

    p.showPage()
    p.save()

    return response