;;; chin-jdtls.el --- Eclipse JDTLS support for Eglot and Project  -*- lexical-binding: t; -*-

;;; Commentary:
;; Keeps Java/JDTLS workspace discovery, server contact, and `jdt://'
;; class-file URI handling isolated from the generic `chin-sense' layer.

;;; Code:

(require 'cl-lib)
(require 'eglot)
(require 'project)

;;; Project and workspace

(defconst chin/jdtls-workspace-marker ".jdtls-workspace"
  "Marker file identifying a multi-repository JDTLS workspace root.")

(defconst chin/jdtls-java-root-markers
  '("settings.gradle" "settings.gradle.kts"
    "pom.xml" "build.gradle" "build.gradle.kts")
  "Markers used by the non-VC Java project root fallback.")

(defconst chin/jdtls-ignored-dirs
  '(".git" "target" "build" ".gradle" "node_modules")
  "Directory names excluded from `chin-workspace' file listings and ignores.")

(defun chin/jdtls-workspace-find (dir)
  "Return a `chin-workspace' project when a workspace marker exists above DIR."
  (when-let* ((root (locate-dominating-file dir chin/jdtls-workspace-marker)))
    (cons 'chin-workspace (file-name-as-directory (expand-file-name root)))))

(defun chin/jdtls-workspace-external-roots (root)
  "Return external workspace root directories listed in ROOT's marker file."
  (let ((manifest (expand-file-name chin/jdtls-workspace-marker root))
        (root-dir (file-name-as-directory (expand-file-name root)))
        roots)
    (when (and (file-regular-p manifest) (file-readable-p manifest))
      (with-temp-buffer
        (insert-file-contents manifest)
        (dolist (raw (split-string (buffer-string) "\n" t))
          (let ((line (string-trim raw)))
            (unless (or (string-empty-p line)
                        (string-prefix-p "#" line))
              (let ((dir (file-name-as-directory (expand-file-name line root-dir))))
                (when (and (file-directory-p dir)
                           (not (file-equal-p dir root-dir))
                           (not (member dir roots)))
                  (push dir roots))))))))
    (nreverse roots)))

(defun chin/jdtls-java-project-find (dir)
  "Fallback project finder returning the outermost Java build root above DIR."
  (let ((curr (file-name-as-directory (expand-file-name dir)))
        outermost)
    (catch 'done
      (while t
        (when (cl-some (lambda (marker)
                         (file-exists-p (expand-file-name marker curr)))
                       chin/jdtls-java-root-markers)
          (setq outermost curr))
        (let ((parent (file-name-directory (directory-file-name curr))))
          (if (or (null parent) (equal parent curr))
              (throw 'done nil)
            (setq curr parent)))))
    (when outermost
      (cons 'chin-workspace outermost))))

(defun chin/jdtls--vc-project-for-git-dir (dir)
  "Return a VC project for DIR when it contains a `.git' entry."
  (when (file-exists-p (expand-file-name ".git" dir))
    (let* ((project-find-functions '(project-try-vc))
           (subproj (project-current nil dir)))
      (when (and subproj (nth 1 subproj))
        subproj))))

(defun chin/jdtls--collect-dir-files (dir ignored-dirs fallback)
  "Collect files under DIR, skipping IGNORED-DIRS.
Delegates Git directories to `project-try-vc' and non-Git subdirectories
to FALLBACK."
  (let ((abs-dir (file-name-as-directory (expand-file-name dir))))
    (if-let* ((subproj (chin/jdtls--vc-project-for-git-dir abs-dir)))
        (project-files subproj (list abs-dir))
      (cl-mapcan
       (lambda (entry)
         (let ((base (file-name-nondirectory entry)))
           (cond
            ((member base '("." "..")) nil)
            ((file-directory-p entry)
             (unless (member base ignored-dirs)
               (let ((sub-dir (file-name-as-directory entry)))
                 (if-let* ((subproj (chin/jdtls--vc-project-for-git-dir sub-dir)))
                     (project-files subproj (list sub-dir))
                   (funcall fallback sub-dir)))))
            ((file-regular-p entry)
             (list entry)))))
       (directory-files abs-dir t nil t)))))

(cl-defmethod project-root ((project (head chin-workspace)))
  (cdr project))

(cl-defmethod project-external-roots ((project (head chin-workspace)))
  (chin/jdtls-workspace-external-roots (cdr project)))

(cl-defmethod project-ignores ((_project (head chin-workspace)) _dir)
  (append (cl-call-next-method)
          (mapcar (lambda (dir) (concat dir "/")) chin/jdtls-ignored-dirs)))

(cl-defmethod project-files ((project (head chin-workspace)) &optional dirs)
  (let ((ignored-dirs (append (bound-and-true-p vc-directory-exclusion-list)
                              chin/jdtls-ignored-dirs))
        (fallback (lambda (sub-dir)
                    (cl-call-next-method project (list sub-dir)))))
    (cl-mapcan
     (lambda (dir)
       (chin/jdtls--collect-dir-files dir ignored-dirs fallback))
     (or dirs (list (project-root project))))))

(add-hook 'project-find-functions #'chin/jdtls-workspace-find -50)
(add-hook 'project-find-functions #'chin/jdtls-java-project-find 50)

;;; Language server

(defun chin/jdtls-contact (_interactive project)
  "Return the Eglot contact spec for Java in PROJECT."
  (cond
   ((executable-find "jdtls")
    (let* ((root (directory-file-name
                  (expand-file-name
                   (if project (project-root project) default-directory))))
           (name (file-name-nondirectory root))
           (hash (substring (secure-hash 'sha1 root) 0 8))
           (cache-root (or (getenv "XDG_CACHE_HOME")
                           (expand-file-name "~/.cache")))
           (data-dir (expand-file-name
                      (format "jdtls/%s-%s"
                              (if (string-empty-p name) "root" name)
                              hash)
                      cache-root)))
      `("jdtls" "-data" ,data-dir
        :initializationOptions
        (:extendedClientCapabilities (:classFileContentsSupport t)))))
   ((executable-find "java-language-server")
    '("java-language-server"))
   (t
    (error "No Java language server (jdtls or java-language-server) found"))))

(defun chin/jdtls-server-p (server)
  "Return non-nil when SERVER is a running Eglot server managing Java modes."
  (and server
       (jsonrpc-running-p server)
       (cl-some (lambda (mode)
                  (memq mode '(java-mode java-ts-mode)))
                (eglot--major-modes server))))

(defun chin/jdtls-find-server (&optional filename)
  "Return an active Java Eglot server, preferring the one owning FILENAME."
  (or (and filename
           (let ((server (gethash filename eglot--servers-by-xrefed-file)))
             (and (chin/jdtls-server-p server) server)))
      (let ((server (eglot-current-server)))
        (and (chin/jdtls-server-p server) server))
      (catch 'found
        (maphash
         (lambda (_proj servers)
           (dolist (server servers)
             (when (chin/jdtls-server-p server)
               (throw 'found server))))
         eglot--servers-by-project))))

(add-to-list 'eglot-server-programs
             '((java-mode java-ts-mode) . chin/jdtls-contact))

;;; Class-file URIs

(defconst chin/jdt-uri-prefix "jdt://"
  "URI scheme prefix used by Eclipse JDTLS virtual class files.")

(defconst chin/jdt-uri-regexp "\\`jdt://"
  "Regexp matching Eclipse JDTLS virtual class-file URIs.")

(defconst chin/jdt-classfile-regexp
  "\\`jdt://contents/[^?]+/\\([^/?]+\\.\\(?:class\\|java\\)\\)\\?="
  "Regexp matching a JDTLS class-file URI and capturing its short filename.")

(defun chin/jdt-uri-p (name)
  "Return non-nil when NAME looks like a JDTLS class-file URI."
  (and (stringp name)
       (string-match-p "\\`jdt://contents/[^?]+\\?=" name)
       (not (string-suffix-p "/" name))
       (not (string-match-p "/\\.[^/]*\\'" name))))

(defun chin/jdt-expand-file-name (name &optional dir)
  "Expand NAME relative to DIR when either uses a `jdt://' URI."
  (let ((base (or dir default-directory)))
    (cond
     ((string-prefix-p chin/jdt-uri-prefix name) name)
     ((file-name-absolute-p name) (expand-file-name name))
     ((and (stringp base) (string-prefix-p chin/jdt-uri-prefix base))
      (concat (file-name-as-directory base) name))
     (t (expand-file-name name dir)))))

(defun chin/jdt-insert-file-contents (filename &optional visit beg end replace)
  "Fetch JDTLS class-file contents for FILENAME into the current buffer."
  (let* ((server (or (chin/jdtls-find-server filename)
                     (error "No active JDTLS server for %s" filename)))
         (content (jsonrpc-request
                   server :java/classFileContents
                   (list :uri filename))))
    (unless (stringp content)
      (error "JDTLS returned no class file contents for %s" filename))
    (when (or beg end)
      (setq content (substring content (or beg 0) end)))
    (let ((inhibit-read-only t))
      (when replace
        (delete-region (point-min) (point-max)))
      (save-excursion
        (insert content))
      (when visit
        (setq buffer-file-name filename)
        (set-visited-file-modtime '(0 0))
        (set-buffer-modified-p nil)))
    (list filename (length content))))

(defun chin/jdt-file-name-handler (operation &rest args)
  "Handle `jdt://' URIs by fetching class contents from JDTLS."
  (let ((inhibit-file-name-handlers
         (cons #'chin/jdt-file-name-handler
               (and (eq inhibit-file-name-operation operation)
                    inhibit-file-name-handlers)))
        (inhibit-file-name-operation operation))
    (pcase operation
      ('expand-file-name (apply #'chin/jdt-expand-file-name args))
      ('insert-file-contents (apply #'chin/jdt-insert-file-contents args))
      ('file-truename (car args))
      ('file-exists-p
       (and (chin/jdt-uri-p (car args))
            (not (null (chin/jdtls-find-server (car args))))))
      ('file-readable-p
       (and (chin/jdt-uri-p (car args))
            (not (null (chin/jdtls-find-server (car args))))))
      ('file-writable-p nil)
      ('file-directory-p nil)
      ('file-remote-p nil)
      ('file-attributes nil)
      ('directory-files nil)
      ('vc-registered nil)
      ('verify-visited-file-modtime t)
      ('write-region
       (error "Cannot write read-only JDTLS class file: %s" (nth 2 args)))
      (_ (apply operation args)))))

(defun chin/jdt-setup-buffer ()
  "Configure read-only Java mode for `jdt://' class-file buffers."
  (when (and buffer-file-name
             (string-prefix-p chin/jdt-uri-prefix buffer-file-name))
    (setq buffer-read-only t)
    (when (eq major-mode 'fundamental-mode)
      (funcall (major-mode-remap 'java-mode)))
    (when-let* ((server (chin/jdtls-find-server buffer-file-name))
                (project (eglot--project server)))
      (setq-local default-directory (project-root project)))
    (when (string-match chin/jdt-classfile-regexp buffer-file-name)
      (rename-buffer (match-string 1 buffer-file-name) t))))

(add-to-list 'file-name-handler-alist
             (cons chin/jdt-uri-regexp #'chin/jdt-file-name-handler))
(add-to-list 'auto-mode-alist
             (cons chin/jdt-classfile-regexp #'java-mode))
(add-hook 'find-file-hook #'chin/jdt-setup-buffer)

(provide 'chin-jdtls)
;;; chin-jdtls.el ends here
