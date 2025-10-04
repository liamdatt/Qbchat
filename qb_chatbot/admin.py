from django.contrib import admin
from .models import QuickBooksConnection, QuickBooksAPILog


@admin.register(QuickBooksConnection)
class QuickBooksConnectionAdmin(admin.ModelAdmin):
    list_display = ('user', 'company_name', 'company_id', 'is_active', 'connected_at', 'token_expires_at')
    list_filter = ('is_active', 'connected_at', 'token_expires_at')
    search_fields = ('user__username', 'company_name', 'company_id')
    readonly_fields = ('connected_at', 'updated_at', 'access_token', 'refresh_token')
    
    fieldsets = (
        ('User Information', {
            'fields': ('user', 'is_active')
        }),
        ('Company Information', {
            'fields': ('company_id', 'company_name')
        }),
        ('OAuth Information', {
            'fields': ('scope', 'token_expires_at'),
        }),
        ('Timestamps', {
            'fields': ('connected_at', 'updated_at'),
            'classes': ('collapse',)
        }),
        ('Tokens (Hidden)', {
            'fields': ('access_token', 'refresh_token'),
            'classes': ('collapse',),
            'description': 'Tokens are hidden for security reasons'
        })
    )


@admin.register(QuickBooksAPILog)
class QuickBooksAPILogAdmin(admin.ModelAdmin):
    list_display = ('connection', 'method', 'endpoint', 'status_code', 'response_time_ms', 'created_at')
    list_filter = ('method', 'status_code', 'created_at')
    search_fields = ('endpoint', 'connection__user__username', 'connection__company_name')
    readonly_fields = ('connection', 'endpoint', 'method', 'request_data', 'status_code', 
                      'response_data', 'error_message', 'created_at', 'response_time_ms')
    
    fieldsets = (
        ('Request Information', {
            'fields': ('connection', 'method', 'endpoint', 'created_at', 'response_time_ms')
        }),
        ('Request Data', {
            'fields': ('request_data',),
            'classes': ('collapse',)
        }),
        ('Response Information', {
            'fields': ('status_code', 'error_message')
        }),
        ('Response Data', {
            'fields': ('response_data',),
            'classes': ('collapse',)
        })
    )
    
    def has_add_permission(self, request):
        return False  # Don't allow manual creation of logs
    
    def has_change_permission(self, request, obj=None):
        return False  # Don't allow editing of logs