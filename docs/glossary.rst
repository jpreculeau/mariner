Glossary
========

The words that the other pages use, and that you may not know yet.

.. glossary::

   access key
     A way to sign in to Meepearl from the Internet with your phone or computer
     and its own lock (fingerprint, face or unlock code). It stands for the
     password and the one-time code together. Browsers call it a *passkey*: the
     same thing under another name. See :doc:`password-and-settings`.

   architecture
     The kind of processor a computer has. Meepearl's package is made for
     ``arm64`` (a Raspberry Pi on 64-bit Raspberry Pi OS), ``amd64`` (an
     ordinary 64-bit computer) or ``armhf`` (32-bit Raspberry Pi OS). See
     :doc:`install`.

   board
     The small computer that runs Meepearl and is wired to the printer, such as
     a Raspberry Pi. See :doc:`hardware-setup`.

   certificate
     A file that proves to your browser who is on the other end of a
     connection. Meepearl makes its own, so the browser warns that it is not
     trusted at first. The connection is encrypted all the same. See
     :doc:`https`.

   codename
     The short name of a Debian release, such as ``bookworm`` (Debian 12) or
     ``trixie`` (Debian 13). The name of a package file says which codename
     it is made for. See :doc:`install`.

   .deb (file)
     The file format of a package, the kind that Debian and Raspberry Pi OS
     install. Its name says the release and the architecture it is made for.
     See :doc:`install`.

   firewall
     A set of rules in the system that decides which network connections are
     let in and which are refused. Meepearl can put one on its computer, so that
     from outside the local network only its HTTPS page answers. See
     :doc:`internet`.

   hash
     The result of a calculation on a password that cannot be turned back into
     the password. Meepearl keeps a hash, so it cannot read the password back.
     See :doc:`password-and-settings`.

   HTTPS
     The way a browser talks to Meepearl's page: the connection is encrypted, so
     what goes across the network cannot be read by others. See :doc:`https`.

   layer
     One slice of the object in a print. The page shows the current layer and
     the total number of layers. See :doc:`first-visit-and-first-print`.

   local network
     The network of your home or workshop, the devices that share the same
     router. See :doc:`internet`.

   one-time code
     A six-digit code that an application on your phone gives you, and that
     changes every half minute. From the Internet, you type it after your
     password. See :doc:`password-and-settings`.

   package
     A file that holds a program and what it needs, ready to install with one
     command. Meepearl comes as a package. See :doc:`install`.

   port
     A number that tells a computer which program a connection is for. By
     default Meepearl answers on port 5443 for its HTTPS page and on port 5000
     for the address without HTTPS. See :doc:`https`.

   public name
     The name on the Internet that leads to your router, and from there to
     Meepearl. See :doc:`password-and-settings`.

   router
     The box that connects your home network to the Internet. Its own page
     lists the devices on your network, with their addresses. See
     :doc:`flash-the-card`.

   serial port
     A connection that sends data one bit after the other, over a few wires.
     Meepearl talks to the printer through one, at ``/dev/serial0`` on the
     board. See :doc:`hardware-setup`.

   slicer
     The program that turns a 3D model into the file a printer reads. In it you
     choose your printer's model. See :doc:`first-visit-and-first-print`.

   ssh
     A way to type commands on another computer over the network, from a
     terminal on your own computer. See :doc:`flash-the-card`.

   sudo
     A command that runs the command after it with the rights of the
     administrator. It may ask for the password of your account. See
     :doc:`install`.

   terminal
     A window where you type commands, rather than click on buttons. Your
     computer has one, and an ``ssh`` session is one on the board.

   TOTP
     The standard that your phone's application uses to make the one-time
     code. Any application that speaks TOTP can be used. See
     :doc:`password-and-settings`.

   USB gadget
     A mode of the board in which it shows a USB drive to the device plugged
     into its USB port. Here, the printer sees the drive that holds the files
     to print. See :doc:`setup-script`.
