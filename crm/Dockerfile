FROM espocrm/espocrm:10.1.8

COPY apache.conf /etc/apache2/conf-available/crm.conf
RUN a2enmod --quiet remoteip && a2enconf --quiet crm

COPY start.sh /usr/local/bin/
ENTRYPOINT ["start.sh"]
CMD ["apache2-foreground"]

COPY module custom/Espo/Modules/Legal
COPY client client/legal
COPY --from=instructions *.md /srv/instructions/
