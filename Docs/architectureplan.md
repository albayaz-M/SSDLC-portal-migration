### this is to create a web application, where security team can complete the SSDLC process and provide confirmation for feature or product.

This will be followed for many products in a organization, with different SDLC phase for each of the feature.

### Teams involved.
1. AppSec team
2. Network team
3. VAPT team
many more.



### flow

Login with microsoft/ cred login

Home page
|----------->Create SDLC phase Option
|---------->Create teams Option
|---------->Create Products Option
|---------->Existing products
                |Create Features
                |Select Existing feature
                            |--------------->Select Team
                                    |--------------->Select SDLC phase
                                                            |------------------>Input details
                                                            |------------------->Result
                                                            |------------------->Status
                                                            |------------------->Comments
                                                            |------------------->Status (Open, inprogress, started, approved, delciend)
                                                            |------------------->Document detail
                                                            |------------------->Timeline (Datetime)
Side tab of home page
    |------------>Manage SDLC(Crud)
    |------------>Manage Team (CRUD)
    |------------>Manage project(crud)
                        |---------------->Manage Features (Crud)
    |------------>Manage users



#### Manage SDLC must contain
1. Requirement
2. Design
3. Development
4. Testing
5. Deployment
6. Maintainance.


### Project can have 
1. Project name *
2. Product type (SaaS, component, ..) *
3. Descrption
4. URls

### Features
1. Feature name *
2. Feature description
3. Status
4. Timeline
5. Documents


### users
1. Name*
2. Email*
3. Role


### Team
1. Team name *
2. Team descrption *
3. Team stength
4. Role description
 
