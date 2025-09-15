Transcoder

Transcoder is a client-server application that facilitates media file transcoding. The client, built with PyQt6, runs on Windows and communicates with the server, which is built in Python and runs on Kali Linux. The server handles transcoding of media files or URLs using ffmpeg and yt-dlp.

Features
1. Client (Windows):

       Graphical interface built with PyQt6.
   
       Allows users to upload files or provide media URLs.

       Select output formats (MP4 or MOV).

       Displays transcoding progress and status updates.

2. Server (Kali Linux):

          Listens for incoming client connections.

          Transcodes media to MP4 or MOV using ffmpeg.

          Downloads media from URLs using yt-dlp and transcodes them.

          Returns the transcoded file to the client.


Requirements:

    Client (Windows):
  
        Python 3.x

        PyQt6 (pip install PyQt6)


    Server (Kali Linux):

        Python 3.x

        ffmpeg (sudo apt install ffmpeg)

        yt-dlp (pip install yt-dlp)

        requests (pip install requests)
