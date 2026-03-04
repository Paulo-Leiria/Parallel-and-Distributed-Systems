FROM nginx:latest

# Remove a configuração padrão (opcional)
RUN rm /etc/nginx/conf.d/default.conf

# Copia o nginx.conf personalizado para o local correto
COPY nginx.conf /etc/nginx/nginx.conf
