from django.urls import path
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from . import views

urlpatterns = [
    # Authentication URLs
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('reset-password/', views.reset_password, name='reset_password'),
    
    # Home
    path('', views.home, name='home'),
    
    # Profile
    path('profile/', views.profile, name='profile'),
    path('profile/reset-password/', views.password_profile_reset, name='password_profile_reset'),
    
    # Products
    # Consolidated product URLs into a single, clean pattern
    path('product/<int:product_id>/', views.product_detail, name='product_detail'),
    path('search/', views.search, name='search'),
    path('buy-now/<int:product_id>/', views.buy_now, name='buy_now'),
    path('checkout/', views.checkout, name='checkout'),
    
    # Cart
    path('add_to_cart/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('view_cart/', views.view_cart, name='view_cart'),
    path('update_cart_item/<int:product_id>/', views.update_cart_item, name='update_cart_item'),
    path('delete_cart_item/<int:product_id>/', views.delete_cart_item, name='delete_cart_item'),
    
    # Orders
    path('confirm_order/', views.confirm_order, name='confirm_order'),
    path('order/<int:order_id>/', views.order_details, name='order_details'),
    path('order-history/', views.order_history, name='order_history'),
    path('download_invoice/<int:order_id>/', views.download_invoice, name='download_invoice'),
    
    # Payment
    path('order/<int:order_id>/process-payment/', views.process_payment, name='process_payment'),
    path('order/<int:order_id>/success/', views.order_success, name='order_success'),
    
    # Reviews
    path('review/delete/<int:review_id>/', views.delete_review, name='delete_review'),
    # You had a duplicate `submit_review` URL, which has been removed as it's handled within `product_detail`
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)